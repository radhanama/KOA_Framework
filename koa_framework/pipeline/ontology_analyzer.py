"""Ontology Analyzer — auto-extracts structure from any ontology file.

Supports OWL/RDF, CSV, and Prolog ontology formats.
Extracts classes, hierarchy, properties, relationships, and namespaces.
Produces both structured dicts and human-readable text for LLM prompts.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List

logger = logging.getLogger(__name__)

_MAX_CLASSES_FOR_ANALYSIS = 200
_MAX_RELATIONS_FOR_ANALYSIS = 150


class OntologyAnalyzer:
    """Extracts structural information from an ontology file for LLM analysis."""

    def __init__(self, ontology_name: str, source_path: Path):
        self.ontology_name = ontology_name
        self.source_path = Path(source_path)
        self.classes: List[str] = []
        self.relationships: List[Dict[str, str]] = []
        self.hierarchy: List[Dict[str, str]] = []
        self.properties: List[str] = []
        self.namespaces: List[str] = []
        self.description: str = ""
        self.format: str = "unknown"

    def analyze(self) -> Dict[str, Any]:
        """Analyze the ontology and return a structural summary."""
        suffix = self.source_path.suffix.lower()

        if suffix in (".owl", ".rdf", ".xml", ".ttl", ".n3"):
            self._analyze_rdf()
        elif suffix == ".csv":
            self._analyze_csv()
        elif suffix == ".pl":
            self._analyze_prolog()
        else:
            logger.warning(f"Unknown format: {suffix}, trying as RDF/OWL")
            self._analyze_rdf()

        return self._build_summary()

    # ── RDF / OWL ────────────────────────────────────────────────────────

    def _analyze_rdf(self) -> None:
        """Analyze RDF/OWL ontology."""
        try:
            from rdflib import Graph as RDFGraph
            from rdflib.namespace import RDFS, RDF, OWL
        except ImportError:
            logger.error("rdflib not installed — cannot analyze OWL ontology")
            return

        self.format = "OWL/RDF"
        g = RDFGraph()

        suffix = self.source_path.suffix.lower()
        fmt = "turtle" if suffix == ".ttl" else ("n3" if suffix == ".n3" else "xml")

        try:
            g.parse(str(self.source_path), format=fmt)
        except Exception as exc:
            logger.error(f"Failed to parse {self.source_path}: {exc}")
            return

        # Namespaces
        for prefix, ns in g.namespaces():
            if prefix:
                self.namespaces.append(f"{prefix}: {ns}")

        # Classes with labels
        class_uris = set()
        for s, _, _ in g.triples((None, RDF.type, OWL.Class)):
            class_uris.add(s)
        for s, _, _ in g.triples((None, RDF.type, RDFS.Class)):
            class_uris.add(s)

        for uri in sorted(class_uris, key=str)[:_MAX_CLASSES_FOR_ANALYSIS]:
            label = self._get_rdf_label(g, uri)
            if label:
                self.classes.append(label)
            else:
                local = str(uri).split("#")[-1].split("/")[-1]
                if local and not local.startswith("_"):
                    self.classes.append(local.replace("_", " "))

        # Hierarchy (subClassOf)
        for s, _, o in g.triples((None, RDFS.subClassOf, None)):
            s_label = self._get_rdf_label(g, s) or str(s).split("#")[-1].split("/")[-1]
            o_label = self._get_rdf_label(g, o) or str(o).split("#")[-1].split("/")[-1]
            if s_label and o_label:
                self.hierarchy.append({"child": s_label, "parent": o_label})
        self.hierarchy = self.hierarchy[:_MAX_RELATIONS_FOR_ANALYSIS]

        # Object properties
        for s, _, _ in g.triples((None, RDF.type, OWL.ObjectProperty)):
            label = self._get_rdf_label(g, s)
            if label:
                self.properties.append(label)
            else:
                local = str(s).split("#")[-1].split("/")[-1]
                if local:
                    self.properties.append(local.replace("_", " "))

        # Ontology description
        for s, _, _ in g.triples((None, RDF.type, OWL.Ontology)):
            for _, _, comment in g.triples((s, RDFS.comment, None)):
                self.description = str(comment)[:500]
                break

        logger.info(
            f"  📊 {self.ontology_name}: {len(self.classes)} classes, "
            f"{len(self.hierarchy)} hierarchy relations, "
            f"{len(self.properties)} properties"
        )

    @staticmethod
    def _get_rdf_label(g, uri) -> str:
        """Get rdfs:label for a URI."""
        from rdflib.namespace import RDFS
        for _, _, label in g.triples((uri, RDFS.label, None)):
            return str(label)
        return ""

    # ── CSV ──────────────────────────────────────────────────────────────

    def _analyze_csv(self) -> None:
        """Analyze CSV-based ontology (e.g., CSO CSV format)."""
        self.format = "CSV"
        try:
            import pandas as pd
        except ImportError:
            logger.error("pandas not installed — cannot analyze CSV")
            return

        try:
            df = pd.read_csv(
                self.source_path, names=["concept", "related", "relation"], dtype=str,
            )
        except Exception as exc:
            logger.error(f"Failed to read CSV {self.source_path}: {exc}")
            return

        concepts = df["concept"].dropna().unique().tolist()
        self.classes = [str(c).replace("_", " ") for c in concepts[:_MAX_CLASSES_FOR_ANALYSIS]]

        rel_types = df["relation"].dropna().unique().tolist()

        for _, row in df.head(_MAX_RELATIONS_FOR_ANALYSIS).iterrows():
            self.relationships.append({
                "from": str(row.get("concept", "")),
                "to": str(row.get("related", "")),
                "type": str(row.get("relation", "")),
            })

        self.description = (
            f"CSV ontology with {len(concepts)} concepts "
            f"and relations: {', '.join(rel_types)}"
        )
        logger.info(
            f"  📊 {self.ontology_name}: {len(self.classes)} concepts, "
            f"{len(rel_types)} relation types"
        )

    # ── Prolog ───────────────────────────────────────────────────────────

    def _analyze_prolog(self) -> None:
        """Analyze Prolog-based ontology (like UFO .pl files)."""
        self.format = "Prolog"
        try:
            content = self.source_path.read_text(encoding="utf-8")
        except Exception as exc:
            logger.error(f"Failed to read Prolog {self.source_path}: {exc}")
            return

        import re

        predicates = set()
        for match in re.finditer(r"^(\w+)\(", content, re.MULTILINE):
            predicates.add(match.group(1))

        self.classes = sorted(predicates)[:_MAX_CLASSES_FOR_ANALYSIS]
        self.description = f"Prolog ontology with {len(predicates)} predicates"

        lines = [
            l.strip()
            for l in content.split("\n")
            if l.strip() and not l.strip().startswith("%")
        ]
        for line in lines[:_MAX_RELATIONS_FOR_ANALYSIS]:
            self.relationships.append({"fact": line})

        logger.info(f"  📊 {self.ontology_name}: {len(predicates)} Prolog predicates")

    # ── Output builders ──────────────────────────────────────────────────

    def _build_summary(self) -> Dict[str, Any]:
        """Build a structured summary for LLM consumption."""
        return {
            "ontology_name": self.ontology_name,
            "format": self.format,
            "description": self.description,
            "num_classes": len(self.classes),
            "num_hierarchy_relations": len(self.hierarchy),
            "num_properties": len(self.properties),
            "num_relationships": len(self.relationships),
            "classes_sample": self.classes[:_MAX_CLASSES_FOR_ANALYSIS],
            "hierarchy_sample": self.hierarchy[:50],
            "properties_sample": self.properties[:50],
            "relationships_sample": self.relationships[:50],
            "namespaces": self.namespaces[:20],
        }

    def build_context_text(self) -> str:
        """Build a human-readable text summary for prompt injection."""
        sections = []
        sections.append(f"Ontology: {self.ontology_name} (format: {self.format})")

        if self.description:
            sections.append(f"Description: {self.description}")

        if self.classes:
            sections.append(
                f"Classes/Concepts ({len(self.classes)} samples):\n"
                + "\n".join(f"  - {c}" for c in self.classes[:80])
            )

        if self.hierarchy:
            hier_lines = [f"  - {h['child']} ⊂ {h['parent']}" for h in self.hierarchy[:40]]
            sections.append(f"Hierarchy (sample):\n" + "\n".join(hier_lines))

        if self.properties:
            sections.append(
                f"Properties ({len(self.properties)}):\n"
                + "\n".join(f"  - {p}" for p in self.properties[:30])
            )

        if self.relationships:
            if "fact" in self.relationships[0]:
                rel_lines = [f"  {r['fact']}" for r in self.relationships[:30]]
            else:
                rel_lines = [
                    f"  - {r.get('from', '?')} --[{r.get('type', '?')}]--> {r.get('to', '?')}"
                    for r in self.relationships[:30]
                ]
            sections.append(f"Relations (sample):\n" + "\n".join(rel_lines))

        return "\n\n".join(sections)
