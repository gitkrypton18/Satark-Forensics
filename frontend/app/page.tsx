const stages = ["Artifacts", "Observations", "Entities", "Risk", "Incidents", "Campaigns"];

export default function Home() {
  return <main className="shell">
    <header className="topbar"><div className="brand"><span className="mark">S</span><span>Satark-Forensics</span></div><span className="status"><i /> Foundation online</span></header>
    <section className="hero"><p className="eyebrow">SFIC · Satark Fraud Intelligence &amp; Correlation</p><h1>Turn scattered fraud signals into defensible intelligence.</h1><p className="lede">A focused workspace for collecting suspicious artifacts, correlating evidence, and understanding cyber-fraud campaigns.</p><button>Open investigation workspace <span>→</span></button></section>
    <section className="pipeline"><p className="eyebrow">Core intelligence pipeline</p><div className="stages">{stages.map((stage, index) => <div className="stage" key={stage}><span>{String(index + 1).padStart(2, "0")}</span><strong>{stage}</strong>{index < stages.length - 1 && <b>→</b>}</div>)}</div></section>
  </main>;
}
