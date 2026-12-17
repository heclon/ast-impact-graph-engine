# Architecture

Planned design. `impact/graph.py` exists today.

```
source files -> parser (ast) -> per module facts: definitions, calls, imports
                                        |
                       resolver: scopes, imports, self calls -> edges (caller, callee)
                                        |
         file changed -> update only that module and the modules importing it
                                        |
                          changed symbols -> reverse reachability -> impact set
```

- Only the standard library is used. The tool reads files and never runs the code it analyzes.
- Edges are kept per module, so an edit re-resolves one module and its importers.
- A rebuild from scratch is the reference: after any sequence of edits the incremental graph must have the same edges.
- Calls that cannot be resolved to a project definition are ignored and counted in the report.
