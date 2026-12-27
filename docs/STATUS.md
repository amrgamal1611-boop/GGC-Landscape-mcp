# Test status, version 0.1.2

| Part | Status |
|---|---|
| Calculations, geometry, pricing, revisions | Automated tests, including FAO-56 example 18 and hand calculations |
| MCP connection (stdio) | Automated end-to-end test with the official client |
| Excel BOQ | Recalculated in LibreOffice; totals match the engine |
| DXF | Audited and rendered with ezdxf; not yet opened in AutoCAD |
| Google Maps KMZ | Geometry and XML tested; not yet imported in My Maps |
| NASA POWER climate request | Parser tested with sample data; live request not yet run |
| Windows setup | Built on Windows; install, full project run and removal tested in a temporary profile |
| AutoCAD, SketchUp, Revit scripts | Syntax checked; not yet run inside the apps |

# Roadmap

1. **0.2** Rendering with Blender, EPANET export, and the first live runs in AutoCAD, SketchUp, Revit and My Maps.
2. **0.3** Import irregular plots and measured quantities from DXF; more rates for UAE, Egypt and the Gulf.
3. **0.4** Hourly cooling load, drainage falls, swimming pools and shade structures.
4. **1.0** After an independent engineering review of each calculation module.
