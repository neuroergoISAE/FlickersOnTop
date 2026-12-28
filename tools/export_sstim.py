"""Describe the intended periodic targets in a saved FlickersOnTop layout."""

import argparse
import math
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

import sstim
from rdflib import Literal, RDFS


def describe(root, base):
    if root.tag != "ArrayOfFlicker" or not len(root):
        raise ValueError("Expected a non-empty ArrayOfFlicker")

    layout = sstim.Stimulus(
        base, label="FlickersOnTop target layout",
        description="Configured waveforms, rates and starting phases before display timing.",
    )
    phases = {}
    for index, target in enumerate(root, 1):
        # Names can repeat in the GUI. Keep the XML row as part of the label.
        label = f"{index}. {target.findtext('Name') or 'Flicker'}"
        kind = target.findtext("Type")
        if target.tag != "Flicker" or kind not in ("Sine", "Square"):
            raise ValueError(f"{label}: expected a Sine or Square flicker, got {kind!r}")
        try:
            hz = float(target.findtext("Frequency", ""))
            degrees = float(target.findtext("Phase", ""))
        except ValueError as exc:
            raise ValueError(f"{label}: expected numeric Frequency and Phase") from exc
        if not math.isfinite(hz) or hz <= 0 or not math.isfinite(degrees):
            raise ValueError(f"{label}: expected positive Hz and finite phase in degrees")

        signal = layout.signal(hz=hz, shape=kind.lower())
        layout.channel(
            label, signal=signal, modality="visual", medium="visual-light",
            placement="eyes", parameter="luminance", mechanism="direct-presentation",
        )
        phases[label] = Decimal(str(degrees % 360)) / 360

    # Phase belongs to the channel. The XML uses degrees and SSTIM uses cycles.
    graph = layout.graph()
    initial_phase = graph.namespace_manager.expand_curie("sstim-ex:hasInitialPhase")
    for label, phase in phases.items():
        channel = graph.value(predicate=RDFS.label, object=Literal(label), any=False)
        graph.add((channel, initial_phase, Literal(phase)))
    return graph


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", type=Path)
    parser.add_argument("output", type=Path, help="New Turtle file (.ttl)")
    parser.add_argument("--base", required=True, help="Unique layout URL ending in / or #")
    args = parser.parse_args()
    try:
        if args.output.exists():
            parser.error(f"{args.output} already exists")
        graph = describe(ET.parse(args.layout).getroot(), args.base)
        report = sstim.validate(graph, profile="full", version="0.22.0")
        if not report.ok:
            parser.error(str(report))
        turtle = graph.serialize(format="turtle")
        with args.output.open("x", encoding="utf-8") as output:
            output.write(turtle)
    except (OSError, ET.ParseError, ValueError, sstim.SstimError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
