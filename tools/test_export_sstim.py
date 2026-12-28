"""Run with python -m unittest discover -s tools."""

import unittest
from decimal import Decimal
from xml.etree import ElementTree as ET

from rdflib import Literal, RDFS

from export_sstim import describe


BASE = "https://example.org/layouts/test/"


class LayoutTest(unittest.TestCase):
    def test_repeated_names_and_phase_wrap(self):
        root = ET.fromstring("""
            <ArrayOfFlicker>
              <Flicker><Name>A</Name><Type>Sine</Type>
                <Frequency>8.2</Frequency><Phase>-90</Phase></Flicker>
              <Flicker><Name>A</Name><Type>Square</Type>
                <Frequency>8.4</Frequency><Phase>360</Phase></Flicker>
            </ArrayOfFlicker>
        """)
        graph = describe(root, BASE)
        term = graph.namespace_manager.expand_curie
        for row, hz, phase, shape in [
            (1, "8.2", "0.75", "sstim-v:shapeSine"),
            (2, "8.4", "0", "sstim-v:shapeSquare"),
        ]:
            target = graph.value(predicate=RDFS.label, object=Literal(f"{row}. A"))
            self.assertIsNotNone(target)
            cycles = graph.value(target, term("sstim-ex:hasInitialPhase"))
            self.assertEqual(cycles.toPython(), Decimal(phase))
            rendering = graph.value(target, term("sstim:hasSignalRendering"))
            signal = graph.value(rendering, term("sstim:rendersSignal"))
            rate = graph.value(signal, term("sstim:hzMin"))
            self.assertEqual(rate.toPython(), Decimal(hz))
            waveform = graph.value(signal, term("sstim:hasSignalShape"))
            self.assertEqual(waveform, term(shape))

    def test_reject_incomplete_or_nonperiodic_layout(self):
        root = ET.Element("ArrayOfFlicker")
        with self.assertRaises(ValueError):
            describe(root, BASE)
        target = ET.SubElement(root, "Flicker")
        kind = ET.SubElement(target, "Type")
        frequency = ET.SubElement(target, "Frequency")
        ET.SubElement(target, "Phase").text = "0"
        for shape, rate in [("Random", "8"), ("Sine", "0"), ("Square", "nan")]:
            kind.text, frequency.text = shape, rate
            with self.assertRaises(ValueError):
                describe(root, BASE)
