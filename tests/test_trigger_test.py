"""Prueba mínima de triggers: construcción (datos sintéticos)."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from gd_brainfuck_importer import trigger_test
from gd_brainfuck_importer.gd_keys import is_trigger
from gd_brainfuck_importer.group_refs import groups_defined, references_of
from gd_brainfuck_importer.level_codec import LevelContent
from gd_brainfuck_importer.level_objects import LevelObject
from gd_brainfuck_importer.save_file import SaveFile
from tests.support import write_synthetic_save


class TestTriggerTest(unittest.TestCase):

    def test_cases_are_consistent(self):
        objects = [LevelObject.parse(r, i) for i, r in enumerate(trigger_test.all_objects())]
        members = groups_defined(objects)
        for obj in objects:
            if is_trigger(obj.object_id):
                # Forma de GD 2.1: todos los triggers llevan 36,1.
                self.assertEqual(obj.get("36"), "1", obj.serialize())
                for ref in references_of(obj)[0]:
                    self.assertIn(ref.group, members, obj.serialize())
        # Cada grupo objetivo tiene un único dueño: los casos no se mezclan.
        self.assertTrue(all(len(v) == 1 for v in members.values()))
        positions = [(o.x, o.y) for o in objects]
        self.assertEqual(len(positions), len(set(positions)))

    def test_inject6_keeps_inject5_trigger_keys_and_is_visible(self):
        def triggers(cases):
            out = []
            for case in cases:
                for raw in case.objects:
                    obj = LevelObject.parse(raw)
                    if is_trigger(obj.object_id):
                        out.append([(k, v) for k, v in obj.pairs if k not in ("2", "3")])
            return out
        self.assertEqual(triggers(trigger_test.CASES), triggers(trigger_test.CASES_V2))
        objects = [LevelObject.parse(r, i) for i, r in enumerate(trigger_test.all_objects(trigger_test.CASES_V2))]
        members = groups_defined(objects)
        for case in trigger_test.CASES_V2:
            parsed = [LevelObject.parse(r) for r in case.objects]
            blocks = [o for o in parsed if o.object_id == "1"]
            labels = [o for o in parsed if o.object_id == "914"]
            self.assertEqual(len(blocks), 1)
            self.assertGreaterEqual(float(labels[0].y) - float(blocks[0].y), 60)
            # El trigger que se activa al pasar está a 150–200 unidades del bloque.
            starters = [o for o in parsed if is_trigger(o.object_id) and o.get("62") is None]
            for t in starters:
                self.assertLessEqual(float(blocks[0].x) - float(t.x), 200, case.name)
        for obj in objects:
            for ref in references_of(obj)[0]:
                self.assertIn(ref.group, members)

    def test_inject8_is_consistent(self):
        objects = [LevelObject.parse(r, i) for i, r in enumerate(trigger_test.all_objects(trigger_test.CASES_V3))]
        positions = [(o.x, o.y) for o in objects]
        self.assertEqual(len(positions), len(set(positions)))
        members = groups_defined(objects)
        counts = [o for o in objects if o.object_id == "1811"]
        self.assertEqual(len(counts), 6)
        for ic in counts:
            # Se activa al pasar, activa (56) un grupo que solo tiene un Toggle Spawn Triggered.
            self.assertIsNone(ic.get("62"))
            self.assertEqual(ic.get("56"), "1")
            group = int(ic.get("51"))
            owners = [o for o in objects if group in o.groups]
            self.assertEqual(len(owners), 1)
            toggle = owners[0]
            self.assertEqual((toggle.object_id, toggle.get("62")), ("1049", "1"))
            self.assertGreater(float(toggle.x), 4000)
            self.assertIn(int(toggle.get("51")), members)
            # El bloque del caso está 150 unidades después de su Instant Count.
            block = [o for o in objects if o.object_id == "1" and int(toggle.get("51")) in o.groups][0]
            self.assertEqual(float(block.x) - float(ic.x), 150)
        # El item 11 se prepara antes del primer Instant Count; los modos cubren sin 88, 1 y 2 en los dos items.
        setup = LevelObject.parse(trigger_test.V3_SETUP_PICKUP)
        self.assertLess(float(setup.x), min(float(ic.x) for ic in counts))
        self.assertEqual(sorted((ic.get("80"), ic.get("88") or "-") for ic in counts),
                         [("11", "-"), ("11", "1"), ("11", "2"), ("12", "-"), ("12", "1"), ("12", "2")])
        # Los Pickup de comprobación en el editor no se ejecutan: grupo 99 Spawn Triggered y nadie lo lanza.
        editor_only = [o for o in objects if o.object_id == "1817" and 99 in o.groups]
        self.assertEqual(len(editor_only), 2)
        self.assertTrue(all(o.get("62") == "1" for o in editor_only))
        self.assertFalse(any(o.get("51") == "99" for o in objects))

    def test_inject9_is_consistent(self):
        objects = [LevelObject.parse(r, i) for i, r in enumerate(trigger_test.all_objects(trigger_test.CASES_V4))]
        positions = [(o.x, o.y) for o in objects]
        self.assertEqual(len(positions), len(set(positions)))
        members = groups_defined(objects)
        for obj in objects:
            target = obj.get("51")
            if target is not None:
                self.assertIn(int(target), members, obj.serialize())
        # El bucle M lleva 87 en todos sus triggers y el control N en ninguno.
        def loop(groups):
            return [o for o in objects if o.object_id in ("1817", "1268", "1811") and set(o.groups) & groups]
        self.assertTrue(all(o.get("87") == "1" for o in loop({60, 61})))
        self.assertTrue(all(o.get("87") is None for o in loop({64, 65})))
        self.assertEqual(len(loop({60, 61})), 5)
        self.assertEqual(len(loop({64, 65})), 4)
        # Cada bloque tiene un único Toggle Spawn Triggered que lo apaga.
        for block in (o for o in objects if o.object_id == "1"):
            toggles = [o for o in objects if o.object_id == "1049" and o.get("51") == str(block.groups[0])]
            self.assertEqual(len(toggles), 1)
            self.assertEqual(toggles[0].get("62"), "1")
        # Override: un solo Pickup con 139 y dos Instant Count de control (= 2 y = 7).
        self.assertEqual(sum(o.get("139") == "1" for o in objects), 1)
        self.assertEqual(sorted(o.get("77") for o in objects if o.object_id == "1811" and o.get("80") == "15"),
                         ["2", "7"])

    def test_inject10_program_and_checks(self):
        from gd_brainfuck_importer.bf_proposal import Assumptions, simulate_gd
        cases = trigger_test.CASES_V5
        self.assertEqual([c.name for c in cases], ["PROG", "A", "B", "C", "T", "X", "Z"])
        program = list(cases[0].objects)
        # Con los supuestos con que se construyó (repetir sin 87) deja a=3, b=4, c=7, tmp=0...
        result = simulate_gd(program, trigger_test._as_built_inject10())
        self.assertTrue(result.finished)
        self.assertEqual({k: result.items.get(k, 0) for k in (1, 2, 3, 4)}, {1: 3, 2: 4, 3: 7, 4: 0})
        # ...pero si sin 87 cada trigger actúa una sola vez, predice lo observado en el juego:
        # a ≠ 3, b = 4, c ≠ 7 y no > 7, tmp ≠ 0 (solo B y Z desaparecieron).
        observed = simulate_gd(program, Assumptions.verified_gd22())
        self.assertEqual({k: observed.items.get(k, 0) for k in (1, 2, 3, 4)}, {1: 2, 2: 4, 3: 1, 4: 1})
        objects = [LevelObject.parse(r, i) for i, r in enumerate(trigger_test.all_objects(cases))]
        positions = [(o.x, o.y) for o in objects]
        self.assertEqual(len(positions), len(set(positions)))
        # Las comprobaciones empiezan después del programa y no comparten grupos ni items con él.
        prog = [LevelObject.parse(r) for r in program]
        prog_groups = {g for o in prog for g in o.groups} | {int(o.get("51")) for o in prog if o.get("51")}
        checks = [LevelObject.parse(r) for c in cases[1:] for r in c.objects]
        self.assertGreater(min(float(o.x) for o in checks), max(float(o.x) for o in prog))
        self.assertFalse(prog_groups & ({g for o in checks for g in o.groups} |
                                        {int(o.get("51")) for o in checks if o.get("51")}))
        self.assertNotIn("20", {o.get("80") for o in prog})
        self.assertFalse(any(o.get("87") for o in objects))

    def test_inject11_two_programs_do_not_share_items_or_groups(self):
        from gd_brainfuck_importer.bf_proposal import Assumptions, simulate_gd
        cases = trigger_test.CASES_V6
        fast, slow = list(cases[0].objects), list(cases[1].objects)
        built = trigger_test._as_built_inject10()
        r1, r2 = simulate_gd(fast, built), simulate_gd(slow, built)
        self.assertEqual({k: r1.items.get(k, 0) for k in (1, 2, 3, 4)}, {1: 3, 2: 4, 3: 7, 4: 0})
        self.assertEqual({k: r2.items.get(k, 0) for k in (31, 32, 33, 34)}, {31: 3, 32: 4, 33: 7, 34: 0})
        # Sin repetición (cada trigger una vez) predice lo observado: a = 2 (a2) y b = 4 (B) en los dos.
        once = Assumptions.verified_gd22()
        o1, o2 = simulate_gd(fast, once), simulate_gd(slow, once)
        self.assertEqual((o1.items.get(1), o1.items.get(2)), (2, 4))
        self.assertEqual((o2.items.get(31), o2.items.get(32)), (2, 4))

        def refs(raws):
            objs = [LevelObject.parse(r) for r in raws]
            return ({g for o in objs for g in o.groups} | {int(o.get("51")) for o in objs if o.get("51")},
                    {o.get("80") for o in objs if o.get("80")})
        (g1, i1), (g2, i2) = refs(fast), refs(slow)
        self.assertFalse(g1 & g2)
        self.assertFalse(i1 & i2)
        # El lento tiene los mismos triggers con retardos × 5.
        delays = lambda raws: sorted(float(LevelObject.parse(r).get("63")) for r in raws if LevelObject.parse(r).get("63"))
        self.assertEqual([round(d * 5, 6) for d in delays(fast)], delays(slow))
        objects = [LevelObject.parse(r, i) for i, r in enumerate(trigger_test.all_objects(cases))]
        positions = [(o.x, o.y) for o in objects]
        self.assertEqual(len(positions), len(set(positions)))
        checks = [LevelObject.parse(r) for c in cases[2:] for r in c.objects]
        self.assertFalse((g1 | g2) & {g for o in checks for g in o.groups})

    def test_inject12_loops_are_isolated(self):
        cases = trigger_test.CASES_V7
        self.assertEqual([c.name for c in cases], ["K0", "K1", "K2", "K3", "Z"])
        objects = [LevelObject.parse(r, i) for i, r in enumerate(trigger_test.all_objects(cases))]
        positions = [(o.x, o.y) for o in objects]
        self.assertEqual(len(positions), len(set(positions)))
        members = groups_defined(objects)
        for obj in objects:
            if obj.get("51") and obj.object_id != "1811":
                self.assertIn(int(obj.get("51")), members, obj.serialize())
        # Cada caso usa su propio item y sus propios grupos.
        per_case = []
        for case in cases:
            objs = [LevelObject.parse(r) for r in case.objects]
            per_case.append(({g for o in objs for g in o.groups}, {o.get("80") for o in objs if o.get("80")}))
        for i in range(len(per_case)):
            for j in range(i + 1, len(per_case)):
                self.assertFalse(per_case[i][0] & per_case[j][0])
                self.assertFalse(per_case[i][1] & per_case[j][1])
        # Ningún trigger lleva 87 (inject9: con 87 el bucle no se repite).
        self.assertFalse(any(o.get("87") for o in objects))

    def test_inject13_compares_with_and_without_87(self):
        from gd_brainfuck_importer.bf_proposal import Assumptions, simulate_gd
        cases = trigger_test.CASES_V8
        self.assertEqual([c.name for c in cases], ["PROG", "A", "B", "C", "T", "L0", "L1", "L2", "Z"])
        program = [LevelObject.parse(r) for r in cases[0].objects]
        self.assertTrue(all(o.get("87") == "1" for o in program if o.get("62") == "1"))
        result = simulate_gd(list(cases[0].objects), Assumptions.gd22_with_multi_trigger())
        self.assertEqual({k: result.items.get(k, 0) for k in (1, 2, 3, 4)}, {1: 3, 2: 4, 3: 7, 4: 0})
        loop = lambda case: [LevelObject.parse(r) for r in case.objects if LevelObject.parse(r).get("62") == "1"
                             and LevelObject.parse(r).object_id != "1049"]
        l0, l1, l2 = cases[5], cases[6], cases[7]
        self.assertFalse(any(o.get("87") for o in loop(l0)))
        self.assertTrue(all(o.get("87") == "1" for o in loop(l1) + loop(l2)))
        # L0 y L1 son el mismo bucle salvo 87 (y sus números de item/grupo/posición).
        shape = lambda case: [(o.object_id, o.get("77"), o.get("88"), o.get("63")) for o in loop(case)]
        self.assertEqual(shape(l0), shape(l1))
        objects = [LevelObject.parse(r, i) for i, r in enumerate(trigger_test.all_objects(cases))]
        positions = [(o.x, o.y) for o in objects]
        self.assertEqual(len(positions), len(set(positions)))
        per_case = [({g for o in (LevelObject.parse(r) for r in c.objects) for g in o.groups},
                     {LevelObject.parse(r).get("80") for r in c.objects} - {None}) for c in cases]
        readers = {"A", "B", "C", "T"}   # comprobaciones: leen a propósito los items del programa
        for i in range(len(per_case)):
            for j in range(i + 1, len(per_case)):
                self.assertFalse(per_case[i][0] & per_case[j][0], (cases[i].name, cases[j].name))
                if not {cases[i].name, cases[j].name} & readers:
                    self.assertFalse(per_case[i][1] & per_case[j][1], (cases[i].name, cases[j].name))

    def test_inject14_variants(self):
        from gd_brainfuck_importer.bf_proposal import Assumptions, simulate_gd
        cases = trigger_test.CASES_V9
        self.assertEqual([c.name for c in cases], ["S1", "S2", "S1a", "S1c", "S2a", "S2c", "S3", "Z"])
        gd22 = Assumptions.gd22_with_multi_trigger()
        s1, s2 = list(cases[0].objects), list(cases[1].objects)
        r1, r2 = simulate_gd(s1, gd22), simulate_gd(s2, gd22)
        self.assertEqual({k: r1.items.get(k, 0) for k in (31, 32, 33, 34)}, {31: 3, 32: 4, 33: 7, 34: 0})
        self.assertEqual({k: r2.items.get(k, 0) for k in (61, 62, 63, 64)}, {61: 3, 62: 4, 63: 7, 64: 0})
        # S1: un solo Spawn por grupo; S2: en cada grupo el primer Spawn es el de mayor retardo.
        parsed = lambda raws: [LevelObject.parse(r, i) for i, r in enumerate(raws)]
        for raws, single in ((s1, True), (s2, False)):
            groups = {}
            for o in parsed(raws):
                if o.object_id == "1268" and o.get("62") == "1":
                    groups.setdefault(o.groups[0], []).append(o)
            for spawns in groups.values():
                if single:
                    self.assertEqual(len(spawns), 1)
                else:
                    delays = [float(o.get("63") or 0) for o in sorted(spawns, key=lambda o: float(o.x))]
                    self.assertEqual(delays, sorted(delays, reverse=True))
        objects = parsed(trigger_test.all_objects(cases))
        positions = [(o.x, o.y) for o in objects]
        self.assertEqual(len(positions), len(set(positions)))
        writers = [cases[0], cases[1], cases[6]]
        sets = [({g for o in parsed(c.objects) for g in o.groups}, {o.get("80") for o in parsed(c.objects)} - {None})
                for c in writers]
        for i in range(3):
            for j in range(i + 1, 3):
                self.assertFalse(sets[i][0] & sets[j][0])
                self.assertFalse(sets[i][1] & sets[j][1])
        checks = [o for c in cases[2:] if c.name != "S3" for o in parsed(c.objects)]
        self.assertFalse({g for s in sets for g in s[0]} & {g for o in checks for g in o.groups})

    def test_inject15_isolates_one_difference_per_case(self):
        from gd_brainfuck_importer.bf_proposal import Assumptions, simulate_gd
        cases = trigger_test.CASES_V10
        self.assertEqual([c.name for c in cases], ["V0", "V1", "V2", "V3", "V4", "V5", "P", "Pa", "Pc", "Z"])
        gd22 = Assumptions.gd22_with_multi_trigger()
        parsed = lambda raws: [LevelObject.parse(r, i) for i, r in enumerate(raws)]
        # Cada V llega a 0 en simulación y su bucle lleva 87.
        for n, case in enumerate(cases[:6]):
            self.assertEqual(simulate_gd(list(case.objects), gd22).items.get(55 + n, 0), 0, case.name)
            loop = [o for o in parsed(case.objects) if o.get("62") == "1" and o.object_id != "1049"]
            self.assertTrue(all(o.get("87") == "1" for o in loop), case.name)
        # V0 tiene la misma forma que S3 sin el Spawn extra.
        shape = lambda objs: [(o.object_id, o.get("77"), o.get("88"), o.get("63"), o.get("139"))
                              for o in objs if o.get("62") == "1" and o.object_id != "1049"]
        s3 = [o for o in parsed(trigger_test.CASES_V9[6].objects) if o.get("51") not in ("193",)
              and 193 not in o.groups]
        self.assertEqual(shape(parsed(cases[0].objects)), shape(s3))
        # P: programa S1 con la vuelta a 0.1 s y resultado correcto en simulación.
        program = list(cases[6].objects)
        result = simulate_gd(program, gd22)
        self.assertEqual({k: result.items.get(k, 0) for k in (81, 82, 83, 84)}, {81: 3, 82: 4, 83: 7, 84: 0})
        delays = {float(o.get("63")) for o in parsed(program) if o.get("63")}
        self.assertEqual(max(delays), 0.1)
        # Posiciones únicas; los casos que escriben no comparten grupos ni items.
        objects = parsed(trigger_test.all_objects(cases))
        positions = [(o.x, o.y) for o in objects]
        self.assertEqual(len(positions), len(set(positions)))
        writers = cases[:7]
        sets = [({g for o in parsed(c.objects) for g in o.groups}, {o.get("80") for o in parsed(c.objects)} - {None})
                for c in writers]
        for i in range(len(sets)):
            for j in range(i + 1, len(sets)):
                self.assertFalse(sets[i][0] & sets[j][0], (writers[i].name, writers[j].name))
                self.assertFalse(sets[i][1] & sets[j][1], (writers[i].name, writers[j].name))
        checks = [o for c in cases[7:] for o in parsed(c.objects)]
        self.assertFalse({g for s in sets for g in s[0]} & {g for o in checks for g in o.groups})

    def test_inject16_counters(self):
        from gd_brainfuck_importer.bf_proposal import Assumptions, simulate_gd
        cases = trigger_test.CASES_V11
        self.assertEqual([c.name for c in cases], ["S", "P", "V6", "V7", "Z", "K", "CNT"])
        gd22 = Assumptions.gd22_with_multi_trigger()
        parsed = lambda raws: [LevelObject.parse(r, i) for i, r in enumerate(raws)]
        everything = trigger_test.all_objects(cases)
        result = simulate_gd(everything, gd22)
        expected = {31: 3, 32: 4, 33: 7, 34: 0, 81: 3, 82: 4, 83: 7, 84: 0, 61: 0, 62: 0}
        self.assertEqual({k: result.items.get(k, 0) for k in expected}, expected)
        # V6 junta las cuatro diferencias; V7 entra al principio del nivel.
        v6 = parsed(cases[2].objects)
        self.assertEqual({o.get("63") for o in v6 if o.object_id == "1268" and o.get("62")}, {"0.04", "0.02"})
        self.assertEqual(sum(1 for o in v6 if o.object_id == "1817"
                             and 261 in o.groups), 3)
        self.assertEqual(min(float(o.x) for o in parsed(cases[3].objects)), 50)
        # Contadores: 11, uno por item, con su etiqueta.
        counters = [o for o in parsed(cases[6].objects) if o.object_id == "1615"]
        self.assertEqual([int(o.get("80")) for o in counters], [31, 32, 33, 34, 81, 82, 83, 84, 61, 62, 21])
        positions = [(o.x, o.y) for o in parsed(everything) if o.object_id != "914"]
        self.assertEqual(len(positions), len(set(positions)))
        writers = cases[:4]
        sets = [({g for o in parsed(c.objects) for g in o.groups}, {o.get("80") for o in parsed(c.objects)} - {None})
                for c in writers]
        for i in range(len(sets)):
            for j in range(i + 1, len(sets)):
                self.assertFalse(sets[i][0] & sets[j][0], (writers[i].name, writers[j].name))
                self.assertFalse(sets[i][1] & sets[j][1], (writers[i].name, writers[j].name))

    def test_defer_exits_puts_exit_first_and_through_a_delayed_spawn(self):
        import json
        document = json.loads(trigger_test.EXAMPLE_JSON.read_text(encoding="utf-8"))
        fixed = trigger_test.defer_exits(document)
        groups = {g["id"] for g in fixed["groups"]}
        loops = 0
        for group in dict.fromkeys(t["group"] for t in fixed["triggers"]):
            counts = [t for t in fixed["triggers"] if t["group"] == group and t["type"] == "Count"]
            bodies = [t for t in counts if t["mode"] == "larger" and t["target"] == 0]
            exits = [t for t in counts if t["mode"] == "equals" and t["target"] == 0 and t.get("spawn") is not None]
            if bodies and exits:
                loops += 1
                self.assertLess(counts.index(exits[0]), counts.index(bodies[0]))
                spawns = [t for t in fixed["triggers"] if t["group"] == exits[0]["spawn"]]
                self.assertEqual([(t["type"], t["delay"]) for t in spawns], [("Spawn", 0.02)])
                self.assertIn(exits[0]["spawn"], groups)
        self.assertEqual(loops, 3)  # el 4.º bucle es el final: su «= 0» no lanza nada
        self.assertEqual(len(fixed["triggers"]), len(document["triggers"]) + 3)
        reordered = trigger_test.defer_exits(document, reorder_only=True)
        self.assertEqual(len(reordered["triggers"]), len(document["triggers"]))

    def test_inject17_fix_cases(self):
        from gd_brainfuck_importer.bf_proposal import Assumptions, simulate_gd
        cases = trigger_test.CASES_V12
        self.assertEqual([c.name for c in cases], ["F", "G", "H", "K", "CNT"])
        parsed = lambda raws: [LevelObject.parse(r, i) for i, r in enumerate(raws)]
        everything = trigger_test.all_objects(cases)
        result = simulate_gd(everything, Assumptions.gd22_with_multi_trigger())
        for base in (31, 61, 81):
            self.assertEqual([result.items.get(base + i, 0) for i in range(4)], [3, 4, 7, 0], base)
        counters = [o for o in parsed(cases[4].objects) if o.object_id == "1615"]
        self.assertEqual([int(o.get("80")) for o in counters], [31, 32, 33, 34, 61, 62, 63, 64, 81, 82, 83, 84, 21])
        positions = [(o.x, o.y) for o in parsed(everything) if o.object_id != "914"]
        self.assertEqual(len(positions), len(set(positions)))
        sets = [({g for o in parsed(c.objects) for g in o.groups}, {o.get("80") for o in parsed(c.objects)} - {None})
                for c in cases[:3]]
        for i in range(3):
            for j in range(i + 1, 3):
                self.assertFalse(sets[i][0] & sets[j][0])
                self.assertFalse(sets[i][1] & sets[j][1])

    def test_inject18_only_counters(self):
        objects = [LevelObject.parse(r, i) for i, r in enumerate(trigger_test.all_objects(trigger_test.CASES_V13))]
        counters = [o for o in objects if o.object_id == "1615"]
        self.assertEqual([int(o.get("80")) for o in counters], [1, 2, 3, 4, 21])
        # No tocan grupos ni items del programa (solo el control K escribe, en el item 21).
        self.assertFalse(any(o.groups for o in objects))
        writers = [o for o in objects if o.object_id == "1817"]
        self.assertEqual([o.get("80") for o in writers], ["21"])

    def test_inject19_only_counters(self):
        objects = [LevelObject.parse(r, i) for i, r in enumerate(trigger_test.all_objects(trigger_test.CASES_V14))]
        self.assertEqual([int(o.get("80")) for o in objects if o.object_id == "1615"], [1, 2, 3, 11, 12, 21, 22, 90])
        self.assertFalse(any(o.groups for o in objects))
        self.assertEqual([o.get("80") for o in objects if o.object_id == "1817"], ["90"])

    def test_suite_option(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            save = write_synthetic_save(tmp / "in.dat", {"PRUEBA": LevelContent("kS38,1_40", "", has_separator=True)})
            with contextlib.redirect_stdout(io.StringIO()):
                code = trigger_test.main(["build", "--input", str(save), "--target-level", "PRUEBA", "--suite", "inject6",
                                          "--output", str(tmp / "o.dat"), "--report", str(tmp / "r.md")])
            self.assertEqual(code, 0)
            written = SaveFile.load(tmp / "o.dat").level("k_0").content().objects
            self.assertEqual(written, trigger_test.all_objects(trigger_test.CASES_V2))
            self.assertIn("(inject6)", (tmp / "r.md").read_text(encoding="utf-8"))

    def test_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            save = write_synthetic_save(tmp / "in.dat", {
                "PRUEBA": LevelContent("kS38,1_40", "", has_separator=True),
                "OTRO": LevelContent("kS38,1_1", "1,1,2,15,3,15;"),
            })
            out, rep = tmp / "o.dat", tmp / "r.md"
            with contextlib.redirect_stdout(io.StringIO()):
                code = trigger_test.main(["build", "--input", str(save), "--target-level", "PRUEBA",
                                          "--output", str(out), "--report", str(rep)])
            self.assertEqual(code, 0)
            written = SaveFile.load(out).level("k_0").content().objects
            self.assertEqual(written, trigger_test.all_objects())
            self.assertIn("VÁLIDO", rep.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
