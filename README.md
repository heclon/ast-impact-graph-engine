# AST Impact Graph Engine

A tool that reads Python source, builds a call graph with its own name resolution, and answers one question fast: if these functions change, what else is affected. It reads files and never runs them. All sample code is made up.

**Status: early scaffold.** The parser for definitions, calls and imports, the resolver, the impact query, the incremental update and the first tests exist.

## The hard part

Names have to be resolved through scopes, imports, aliases, methods and classes. On top of that, the graph has to be updated when a single file changes, touching only what the change can reach, and the result has to equal a complete rebuild.

## Planned scale

5,000 modules and 100,000 functions, an impact query in under 50 ms and an incremental update of one file in under 100 ms. Python with only the standard library.

## Milestones

| # | Milestone | Hours (estimate) |
|---|---|---|
| 1 | Parser, resolver, impact query and incremental update | 4 |
| 2 | Packages, relative imports and `import a.b.c` | 4 |
| 3 | Classes: inheritance, `super()` and attribute calls | 5 |
| 4 | Project generator with a known call graph | 4 |
| 5 | Equivalence tests for incremental updates | 4 |
| 6 | Performance work and benchmarks | 4 |
| 7 | Tests to rerun after a change | 4 |
| 8 | Command line tool and a report | 2 |

## Done when

- The incremental graph equals a full rebuild after 10,000 random edit sequences.
- The impact set equals a plain fixed point reference on every generated project.
- A 100,000 function project answers an impact query in under 50 ms.
- Unresolved calls are counted and reported, never silently dropped.

## Run

```
python3 -m unittest
```
