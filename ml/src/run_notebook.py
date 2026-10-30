"""Execute a notebook using base Python and an optional local pyzmq wheel overlay."""
from __future__ import annotations
import argparse
import asyncio
import json
import os
import sys
from pathlib import Path


def main():
    if sys.platform == 'win32':
        # pyzmq needs add_reader; avoid Tornado's extra selector thread on Windows.
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('notebook', type=Path)
    parser.add_argument('--zmq-overlay', type=Path)
    parser.add_argument('--timeout', type=int, default=180, help='Per-cell timeout; long audit/training cells may need a higher limit.')
    parser.add_argument('--cell-by-cell', action='store_true', help='Wait for a cell index on stdin; inspect each result before sending the next index.')
    parser.add_argument('--preserve-outputs', action='store_true', help='Resume in a new kernel without clearing previously reviewed outputs; use an explicit restoration cell.')
    args = parser.parse_args()
    env = os.environ.copy()
    if args.zmq_overlay:
        overlay = args.zmq_overlay.resolve(strict=True)
        if not (overlay/'zmq').is_dir():
            raise ValueError('Overlay does not contain zmq')
        sys.path.insert(0, str(overlay))
        env['PYTHONPATH'] = str(overlay) + os.pathsep + env.get('PYTHONPATH', '')
    import nbformat
    from nbclient import NotebookClient
    from jupyter_client.kernelspec import KernelSpecManager
    import zmq
    class StreamingNotebookClient(NotebookClient):
        def process_message(self, msg, cell, cell_index):
            if msg.get('msg_type') == 'stream':
                print(json.dumps({'cell_index':cell_index,'stream':msg['content'].get('name'),
                                  'text':msg['content'].get('text','')},ensure_ascii=True),flush=True)
            return super().process_message(msg,cell,cell_index)
    spec = KernelSpecManager().get_kernel_spec('python3')
    if Path(spec.argv[0]).resolve() != Path(sys.executable).resolve():
        raise RuntimeError('python3 kernel does not match the selected interpreter')
    path = args.notebook.resolve(strict=True)
    notebook = nbformat.read(path, as_version=4)
    nbformat.validate(notebook)
    print(f'Executing {path.name} with {sys.executable}; zmq={zmq.__file__}', flush=True)
    client = StreamingNotebookClient(notebook, timeout=args.timeout, startup_timeout=30, kernel_name='python3',
                            resources={'metadata': {'path': str(path.parent)}})
    if args.cell_by_cell:
        if not args.preserve_outputs:
            for cell in notebook.cells:
                if cell.cell_type == 'code':
                    cell.outputs = []
                    cell.execution_count = None
        print('CELL_CHECKPOINT_READY: send one zero-based code-cell index per line, or quit.', flush=True)
        client.reset_execution_trackers()
        with client.setup_kernel(env=env):
            for line in sys.stdin:
                command = line.strip()
                if command == 'quit':
                    break
                index = int(command)
                if not 0 <= index < len(notebook.cells) or notebook.cells[index].cell_type != 'code':
                    raise ValueError('Expected a valid code-cell index')
                try:
                    client.execute_cell(notebook.cells[index], index)
                except BaseException:
                    nbformat.write(notebook,path)
                    print(f'Cell {index} failed; error output saved. Resolve before proceeding.',flush=True)
                    raise
                nbformat.validate(notebook)
                nbformat.write(notebook, path)
                outputs = []
                for output in notebook.cells[index].outputs:
                    if output.output_type == 'stream':
                        outputs.append({'type': 'stream', 'name': output.name, 'text': output.text})
                    elif output.output_type in ('display_data', 'execute_result'):
                        outputs.append({'type': output.output_type, 'text': output.data.get('text/plain', '')})
                    else:
                        outputs.append(dict(output))
                print(json.dumps({'cell_index': index, 'execution_count': notebook.cells[index].execution_count,
                                  'outputs': outputs, 'status': 'executed_saved_waiting_for_review'}, ensure_ascii=True), flush=True)
    else:
        client.execute(env=env)
    nbformat.validate(notebook)
    nbformat.write(notebook, path)
    print(f'Executed and saved outputs: {path}', flush=True)


if __name__ == '__main__':
    main()
