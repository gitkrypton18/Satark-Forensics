from app.domain.contracts import Artifact, ArtifactType, Observation


def test_artifact_and_observation_contracts() -> None:
    artifact = Artifact(type=ArtifactType.url, source="user-upload", content="https://example.com")
    observation = Observation(artifact_id=artifact.id, kind="domain", value="example.com")
    assert observation.artifact_id == artifact.id
