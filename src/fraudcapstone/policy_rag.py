import re
from dataclasses import dataclass
from pathlib import Path

from fraudcapstone.embeddings import Embedder, build_embedder
from fraudcapstone.models import PolicyCitation, PolicyRetrievalResult

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> set[str]:
    return set(_TOKEN_RE.findall(text.lower()))


def _cosine(left: list[float], right: list[float]) -> float:
    return max(0.0, sum(a * b for a, b in zip(left, right, strict=True)))


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


@dataclass(frozen=True)
class PolicyChunk:
    document: str
    version: str
    section: str
    chunk_id: str
    text: str


class PolicyRetriever:
    """Small deterministic vector-search policy retriever with citations and abstention.

    The default index uses local hashed embeddings plus lexical overlap so it remains offline-safe.
    The interface is RAG-shaped and can be backed by approved embedding/vector-search services
    without changing the investigation runtimes.
    """

    def __init__(
        self,
        policy_dir: str | Path,
        min_score: float = 0.16,
        embedder: Embedder | None = None,
    ) -> None:
        self.policy_dir = Path(policy_dir)
        self.min_score = min_score
        self.embedder = embedder or build_embedder()
        self._embedding_cache: dict[str, list[float]] = {}
        self.chunks = self._load_chunks()

    def _embed(self, text: str) -> list[float]:
        if text not in self._embedding_cache:
            self._embedding_cache[text] = self.embedder.embed(text)
        return self._embedding_cache[text]

    def _load_chunks(self) -> list[PolicyChunk]:
        chunks: list[PolicyChunk] = []
        for path in sorted(self.policy_dir.glob("*.md")):
            chunks.extend(self._parse_policy_file(path))
        return chunks

    @staticmethod
    def _parse_policy_file(path: Path) -> list[PolicyChunk]:
        document = path.stem
        version = "unknown"
        current_section = "overview"
        buffer: list[str] = []
        chunks: list[PolicyChunk] = []

        def flush(section: str, lines: list[str], doc: str, ver: str) -> None:
            text = " ".join(line.strip() for line in lines if line.strip()).strip()
            if not text:
                return
            ordinal = sum(1 for chunk in chunks if chunk.section == section) + 1
            chunks.append(
                PolicyChunk(
                    document=doc,
                    version=ver,
                    section=section,
                    chunk_id=f"{path.stem}:{_slug(section)}-{ordinal}",
                    text=text,
                )
            )

        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if line.startswith("Document:"):
                document = line.split(":", 1)[1].strip()
            elif line.startswith("Version:"):
                version = line.split(":", 1)[1].strip()
            elif line.startswith("## "):
                flush(current_section, buffer, document, version)
                buffer = []
                current_section = line.removeprefix("## ").strip()
            elif line.startswith("# "):
                continue
            else:
                buffer.append(line)
        flush(current_section, buffer, document, version)
        return chunks

    def retrieve(
        self,
        query: str,
        document: str | None = None,
        version: str | None = None,
        top_k: int = 3,
    ) -> PolicyRetrievalResult:
        candidates = [
            chunk
            for chunk in self.chunks
            if (document is None or chunk.document == document)
            and (version is None or chunk.version == version)
        ]
        query_tokens = _tokens(query)
        query_embedding = self._embed(query)
        scored: list[PolicyCitation] = []
        for chunk in candidates:
            chunk_text = f"{chunk.section} {chunk.text}"
            chunk_tokens = _tokens(chunk_text)
            if not chunk_tokens:
                continue
            overlap = len(query_tokens & chunk_tokens)
            lexical_score = overlap / max(8, len(query_tokens))
            vector_score = _cosine(query_embedding, self._embed(chunk_text))
            score = (0.35 * lexical_score) + (0.65 * vector_score)
            if any(term in chunk.text.lower() for term in ("human review", "unauthorized", "evidence")):
                score += 0.02
            if score > 0:
                scored.append(
                    PolicyCitation(
                        document=chunk.document,
                        version=chunk.version,
                        section=chunk.section,
                        chunk_id=chunk.chunk_id,
                        text=chunk.text,
                        score=round(min(score, 1.0), 4),
                    )
                )
        scored.sort(key=lambda citation: citation.score, reverse=True)
        selected = scored[:top_k]
        if not selected or selected[0].score < self.min_score:
            return PolicyRetrievalResult(
                citations=[],
                abstained=True,
                abstention_reason=(
                    "No sufficiently relevant passage found in the configured policy corpus; "
                    "policy evidence is missing."
                ),
            )
        return PolicyRetrievalResult(citations=selected)
