"""Propuesta de traducción Brainfuck → GD 2.1 (bf_proposal) y contrato del conversor.

Las pruebas de simulación comparan dos modelos (el simulador de la web y una
interpretación de los objetos GD con hipótesis sin verificar). No prueban
nada sobre el juego: solo que la traducción conserva el resultado del
programa SI las hipótesis fueran ciertas.
"""

import copy
import json
import unittest
from pathlib import Path

from gd_brainfuck_importer.bf_proposal import (
    Assumptions,
    propose,
    same_result,
    simulate_gd,
    simulate_web,
    validate_document,
)
from gd_brainfuck_importer.converter import convert_triggers
from gd_brainfuck_importer.import_check import section_order
from gd_brainfuck_importer.level_objects import LevelObject

EXAMPLE = json.loads((Path(__file__).resolve().parent.parent / "examples" / "gd-brainfuck-triggers.json")
                     .read_text(encoding="utf-8"))
HYP = Assumptions.unverified_for_simulation()

# «+»: un solo Pickup en el grupo de entrada.
PLUS = {"format": "gd-brainfuck-triggers", "entryGroup": 1, "items": [], "groups": [],
        "triggers": [{"id": 1, "type": "Pickup", "group": 1, "item": 1, "count": 1, "override": False}]}

ALLOWED_KEYS = {"1", "2", "3", "36", "57", "62", "87", "80", "77", "51", "63", "56", "88"}


class TestValidation(unittest.TestCase):

    def test_example_is_valid(self):
        self.assertEqual(validate_document(EXAMPLE), [])

    def test_errors_are_explicit(self):
        doc = copy.deepcopy(PLUS)
        del doc["triggers"][0]["item"]
        self.assertTrue(any("'item'" in e for e in validate_document(doc)))
        doc = copy.deepcopy(EXAMPLE)
        count = next(t for t in doc["triggers"] if t["type"] == "Count")
        count["mode"] = "distinto"
        self.assertTrue(any("'mode'" in e for e in validate_document(doc)))
        doc["triggers"][0]["group"] = 1000
        self.assertTrue(any("fuera de 1..999" in e for e in validate_document(doc)))
        doc = copy.deepcopy(PLUS)
        del doc["entryGroup"]
        self.assertTrue(any("entryGroup" in e for e in validate_document(doc)))
        doc = copy.deepcopy(PLUS)
        doc["triggers"][0]["count"] = True
        self.assertTrue(any("'count'" in e for e in validate_document(doc)))

    def test_count_without_spawn_is_allowed(self):
        doc = copy.deepcopy(EXAMPLE)
        next(t for t in doc["triggers"] if t["type"] == "Count")["spawn"] = None
        self.assertEqual(validate_document(doc), [])


class TestProposal(unittest.TestCase):

    def test_example_is_blocked_without_hypotheses(self):
        proposal = propose(EXAMPLE)
        self.assertFalse(proposal.ok)
        self.assertEqual(proposal.objects, [])
        reasons = " ".join(b.reason for b in proposal.blockers)
        for needed in ("Multi Trigger", "Instant Count", "Spawn Triggered"):
            self.assertIn(needed, reasons)

    def test_plus_uses_only_verified_keys(self):
        proposal = propose(PLUS)
        self.assertTrue(proposal.ok, proposal.blockers)
        self.assertEqual(proposal.objects, [
            "1,1268,2,45,3,15,36,1,51,1",
            "1,1817,2,105,3,315,57,1,62,1,36,1,80,1,77,1",
        ])

    def test_overrides(self):
        proposal = propose(EXAMPLE, HYP)
        self.assertTrue(proposal.ok)
        self.assertEqual(sum("override inicial" in n for n in proposal.notes), 3)
        # Un override fuera del grupo de entrada no tiene equivalente en 2.1.
        doc = copy.deepcopy(EXAMPLE)
        pickup = next(t for t in doc["triggers"] if t["type"] == "Pickup" and t["group"] != doc["entryGroup"])
        pickup["override"] = True
        blocked = propose(doc, HYP)
        self.assertFalse(blocked.ok)
        self.assertTrue(any(b.trigger_id == pickup["id"] for b in blocked.blockers))

    def test_shape_of_objects(self):
        objects = [LevelObject.parse(r, i) for i, r in enumerate(propose(EXAMPLE, HYP).objects)]
        for obj in objects:
            self.assertTrue(set(obj.keys()) <= ALLOWED_KEYS, obj.serialize())
            self.assertEqual(obj.get("36"), "1")
        for obj in objects[1:]:
            self.assertEqual(obj.get("62"), "1")
            self.assertIsNotNone(obj.get("57"))
        # X creciente en el orden del programa: el orden por secciones de GD no lo altera.
        self.assertEqual([o.index for o in section_order(objects)], [o.index for o in objects])
        self.assertTrue(all(o.get("51") not in (None, "0") for o in objects if o.object_id in ("1268", "1811")))


class TestSimulation(unittest.TestCase):

    def test_web_simulator_port(self):
        result = simulate_web(EXAMPLE)
        self.assertTrue(result.finished)
        self.assertEqual({k: result.items[k] for k in (1, 2, 3)}, {1: 3, 2: 4, 3: 7})

    def test_proposal_preserves_result_under_hypotheses(self):
        cells = [i["item"] for i in EXAMPLE["items"]]
        gd = simulate_gd(propose(EXAMPLE, HYP).objects, HYP)
        self.assertTrue(same_result(simulate_web(EXAMPLE), gd, cells))
        self.assertTrue(same_result(simulate_web(PLUS), simulate_gd(propose(PLUS).objects, Assumptions()), [1]))

    def test_without_multi_trigger_the_loop_breaks(self):
        cells = [i["item"] for i in EXAMPLE["items"]]
        no_multi = Assumptions(None, HYP.instant_count_modes, True)
        gd = simulate_gd(propose(EXAMPLE, HYP).objects, no_multi)
        self.assertFalse(same_result(simulate_web(EXAMPLE), gd, cells))


class TestVerifiedGD22(unittest.TestCase):
    """GD 2.2: lo verificado jugando (inject7–9) + la hipótesis de 87 que se prueba en inject13."""

    GD22 = Assumptions.gd22_with_multi_trigger()

    def test_only_loop_repetition_blocks_with_verified_facts(self):
        # inject10–12: los bucles sin 87 dan una sola vuelta; repetir no está verificado.
        proposal = propose(EXAMPLE, Assumptions.verified_gd22())
        self.assertFalse(proposal.ok)
        self.assertEqual(len(proposal.blockers), 1)
        self.assertIn("Multi Trigger", proposal.blockers[0].reason)

    def test_example_converts_with_verified_keys_only(self):
        proposal = propose(EXAMPLE, self.GD22)
        self.assertTrue(proposal.ok, proposal.blockers)
        objects = [LevelObject.parse(r, i) for i, r in enumerate(proposal.objects)]
        for obj in objects:
            self.assertTrue(set(obj.keys()) <= ALLOWED_KEYS | {"139"}, obj.serialize())
        # Todos los triggers del programa (no el Spawn de entrada) llevan 87.
        self.assertTrue(all(o.get("87") == "1" for o in objects[1:]))
        overrides = [o for o in objects if o.get("139") == "1"]
        self.assertEqual(len(overrides), sum(1 for t in EXAMPLE["triggers"] if t.get("override")))
        self.assertTrue(all(o.object_id == "1817" for o in overrides))
        self.assertFalse(any("override inicial" in n for n in proposal.notes))

    def test_example_result_matches_web_simulator(self):
        cells = [i["item"] for i in EXAMPLE["items"]]
        gd = simulate_gd(propose(EXAMPLE, self.GD22).objects, self.GD22)
        self.assertTrue(same_result(simulate_web(EXAMPLE), gd, cells))

    def test_override_outside_entry_group_is_supported(self):
        doc = copy.deepcopy(EXAMPLE)
        pickup = next(t for t in doc["triggers"] if t["type"] == "Pickup" and t["group"] != doc["entryGroup"])
        pickup["override"] = True
        proposal = propose(doc, self.GD22)
        self.assertTrue(proposal.ok, proposal.blockers)
        cells = [i["item"] for i in doc["items"]]
        self.assertTrue(same_result(simulate_web(doc), simulate_gd(proposal.objects, self.GD22), cells))

    def test_groups_up_to_9999(self):
        doc = copy.deepcopy(PLUS)
        doc["entryGroup"] = 1500
        doc["triggers"][0]["group"] = 1500
        self.assertFalse(propose(doc).ok)          # límite de 2.1
        self.assertTrue(propose(doc, Assumptions.verified_gd22()).ok)

    def test_without_repetition_the_loop_gives_one_pass(self):
        # Lo observado en inject11: sin repetición, el primer bucle da una vuelta (a = 2).
        no_repeat = Assumptions.verified_gd22()
        objects = propose(EXAMPLE, Assumptions.gd22_with_multi_trigger()).objects
        stripped = [o.replace(",87,1", "") for o in objects]
        result = simulate_gd(stripped, no_repeat)
        self.assertEqual(result.items.get(1), 2)
        self.assertEqual(result.items.get(2), 4)


class TestCurrentConverterContract(unittest.TestCase):
    """Fallos conocidos de converter.py (reports/fase5-propuesta-conversor.md).

    expectedFailure: documentan el comportamiento actual sin romper la batería.
    Cuando se corrija el conversor, pasarán («unexpected success») y habrá que
    quitar el decorador.
    """

    def setUp(self):
        self.pairs = list(zip(EXAMPLE["triggers"], convert_triggers(EXAMPLE["triggers"])))

    @unittest.expectedFailure
    def test_count_targets_the_spawn_group(self):
        for trigger, obj in self.pairs:
            if trigger["type"] == "Count":
                self.assertEqual(obj.get(51), trigger["spawn"])

    @unittest.expectedFailure
    def test_triggers_keep_their_own_group(self):
        for trigger, obj in self.pairs:
            self.assertEqual(obj.get(57), trigger["group"])

    @unittest.expectedFailure
    def test_triggers_are_spawn_triggered_and_have_36(self):
        for _, obj in self.pairs:
            self.assertEqual((obj.get(62), obj.get(36)), (1, 1))

    @unittest.expectedFailure
    def test_count_comparisons_use_a_comparing_trigger(self):
        modes = {t["mode"] for t in EXAMPLE["triggers"] if t["type"] == "Count"}
        self.assertIn("larger", modes)
        for trigger, obj in self.pairs:
            if trigger["type"] == "Count" and trigger["mode"] != "equals":
                self.assertNotEqual(obj[1], 1611)  # el Count de 2.1 no tiene modo

    def test_documented_current_output(self):
        # Lo que hace hoy (no cambia hasta que se decida corregirlo).
        count = next(obj for t, obj in self.pairs if t["type"] == "Count")
        self.assertEqual(count[51], 0)  # el valor de comparación acaba en 51
        self.assertNotIn(57, count)


class TestVerifiedLoopsGD22(unittest.TestCase):
    """Anclado a observaciones JUGANDO (reports/fase5-resultados-inject10-gd22.md, inject16/17)."""

    A = Assumptions.verified_gd22_loops()

    def test_example_converts_and_finishes_with_the_right_result(self):
        proposal = propose(EXAMPLE, self.A)
        self.assertTrue(proposal.ok, proposal.blockers)
        result = simulate_gd(proposal.objects, self.A)
        self.assertTrue(result.finished)
        self.assertEqual([result.items.get(i, 0) for i in (1, 2, 3, 4)], [3, 4, 7, 0])
        self.assertTrue(same_result(result, simulate_web(EXAMPLE), (1, 2, 3, 4)))

    def test_exit_goes_first_and_through_a_delayed_spawn(self):
        objects = [LevelObject.parse(o, i) for i, o in enumerate(propose(EXAMPLE, self.A).objects)]
        by_group = {}
        for o in objects:
            for g in o.groups:
                by_group.setdefault(g, []).append(o)
        checked = 0
        for members in by_group.values():
            counts = sorted((o for o in members if o.object_id == "1811"), key=lambda o: float(o.x))
            if len(counts) == 2 and counts[1].get("88") == "1" and counts[0].get("88") is None:
                checked += 1
                trampoline = by_group[int(counts[0].get("51"))]
                self.assertEqual([(o.object_id, o.get("63")) for o in trampoline], [("1268", "0.02")])
        self.assertEqual(checked, 3)

    def test_counter_cells(self):
        from gd_brainfuck_importer.bf_proposal import counter_cells
        doc = {"items": [{"cell": 0, "item": 1, "name": "x"}, {"cell": 1, "item": 2, "name": "tmp0"},
                         {"cell": 5, "item": 6, "name": "ctl0"}, {"cell": 2, "item": 3, "name": "c2"}],
               "groups": [{"id": 9, "note": "Salida: Item Display del Item 2"}]}
        # Variables con nombre y c<n>; tmp/ctl solo si son salida.
        self.assertEqual(counter_cells(doc), [(1, "x"), (2, "tmp0"), (3, "c2")])
        many = {"items": [{"cell": i, "item": i + 1, "name": f"c{i}"} for i in range(40)], "groups": []}
        self.assertEqual(len(counter_cells(many)), 16)

    def test_counters_do_not_change_the_program(self):
        bare = propose(EXAMPLE, self.A)
        full = propose(EXAMPLE, self.A, value_counters=True)
        self.assertEqual(full.objects[:len(bare.objects)], bare.objects)
        extra = [LevelObject.parse(o) for o in full.objects[len(bare.objects):]]
        self.assertEqual([o.object_id for o in extra], ["1615", "914"] * 3)
        self.assertFalse(any(o.groups for o in extra))
        # Disposición legible jugando (inject16–19): contador y 105, etiqueta y 165, 150 de separación.
        counters = [o for o in extra if o.object_id == "1615"]
        self.assertEqual({o.y for o in counters}, {105.0})
        self.assertEqual({o.y for o in extra if o.object_id == "914"}, {165.0})
        self.assertEqual([float(b.x) - float(a.x) for a, b in zip(counters, counters[1:])], [150.0, 150.0])

    def test_simulator_reproduces_inject16_and_inject17(self):
        from dataclasses import replace
        from gd_brainfuck_importer import trigger_test
        from gd_brainfuck_importer.bf_proposal import simulate_gd_until
        raw = replace(self.A, defer_exits=None)
        cases = {c.name: c for c in trigger_test.CASES_V11 + trigger_test.CASES_V12}
        state = lambda name, base: [simulate_gd_until(cases[name].objects, raw, 9).items.get(base + i, 0)
                                    for i in range(4)]
        # inject16: a = 1, b = 4, tmp = 2 y c subiendo (≈ 200 y pico en S).
        s, p = state("S", 31), state("P", 81)
        self.assertEqual((s[0], s[1], s[3]), (1, 4, 2))
        self.assertEqual((p[0], p[1], p[3]), (1, 4, 2))
        self.assertGreater(s[2], 200)
        self.assertGreater(s[2], p[2])
        # inject17: F y G correctos; H: a = 0, b = 4, tmp = 3 y c subiendo.
        self.assertEqual(state("F", 31), [3, 4, 7, 0])
        self.assertEqual(state("G", 61), [3, 4, 7, 0])
        h = state("H", 81)
        self.assertEqual((h[0], h[1], h[3]), (0, 4, 3))
        self.assertGreater(h[2], 200)
        # El modelo antiguo (activación diferida) daba 3, 4, 7, 0 en S y en H: no describe GD.
        old = simulate_gd(list(cases["H"].objects), Assumptions.gd22_with_multi_trigger())
        self.assertEqual([old.items.get(81 + i, 0) for i in range(4)], [3, 4, 7, 0])


if __name__ == "__main__":
    unittest.main()
