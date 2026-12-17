import random
import unittest

from impact.graph import Graph

A = '''
from b import helper, Widget
import c
def top():
    helper()
    w = Widget()
    c.run()
def unused():
    pass
'''
B = '''
def helper():
    inner()
def inner():
    pass
class Widget:
    def render(self):
        self.draw()
    def draw(self):
        helper()
'''
C = '''
from b import inner as i
def run():
    i()
'''


def reference_impact(edges, changed):
    seen = set(changed)
    while True:
        new = {caller for caller, callee in edges if callee in seen} - seen
        if not new:
            return seen
        seen |= new


class GraphTests(unittest.TestCase):
    def setUp(self):
        self.g = Graph.build({"a": A, "b": B, "c": C})

    def test_edges(self):
        self.assertEqual(self.g.edges(), {
            ("a.top", "b.helper"), ("a.top", "b.Widget"), ("a.top", "c.run"),
            ("b.helper", "b.inner"), ("b.Widget.render", "b.Widget.draw"),
            ("b.Widget.draw", "b.helper"), ("c.run", "b.inner"),
        })

    def test_impact(self):
        self.assertEqual(self.g.impact({"b.inner"}),
                         {"b.inner", "b.helper", "c.run", "b.Widget.draw", "b.Widget.render", "a.top"})
        self.assertEqual(self.g.impact({"a.unused"}), {"a.unused"})

    def test_nested_function_and_syntax_error(self):
        g = Graph.build({"m": "def outer():\n    def inner():\n        pass\n    inner()\n", "bad": "def (:"})
        self.assertEqual(g.edges(), {("m.outer", "m.outer.inner")})
        self.assertTrue(g.mods["bad"].broken)

    def test_impact_matches_fixed_point_reference_on_random_graphs(self):
        for seed in range(100):
            rng = random.Random(seed)
            g = Graph.build(_sources(rng))
            changed = {f"m{rng.randrange(5)}.f{rng.randrange(4)}" for _ in range(2)}
            self.assertEqual(g.impact(changed), reference_impact(g.edges(), changed), seed)


class IncrementalTests(unittest.TestCase):
    def test_update_equals_full_rebuild_after_random_edits(self):
        for seed in range(60):
            rng = random.Random(seed)
            sources = _sources(rng)
            g = Graph.build(sources)
            for step in range(12):
                name = f"m{rng.randrange(5)}"
                sources[name] = _module(rng, int(name[1:]))
                g.update(name, sources[name])
                self.assertEqual(g.edges(), Graph.build(sources).edges(), (seed, step))


def _module(rng, idx):
    lines = []
    for _ in range(rng.randint(0, 2)):
        k = rng.randrange(5)
        if k != idx:
            lines.append(f"from m{k} import f{rng.randrange(4)}")
    for _ in range(rng.randint(0, 2)):
        k = rng.randrange(5)
        if k != idx:
            lines.append(f"import m{k}")
    for fi in range(rng.randint(1, 4)):
        lines.append(f"def f{fi}():")
        body = []
        for _ in range(rng.randint(0, 3)):
            body.append(rng.choice([
                f"    f{rng.randrange(4)}()",
                f"    m{rng.randrange(5)}.f{rng.randrange(4)}()",
            ]))
        lines += body or ["    pass"]
    return "\n".join(lines) + "\n"


def _sources(rng):
    return {f"m{i}": _module(rng, i) for i in range(5)}


if __name__ == "__main__":
    unittest.main()
