# v0.2.1 visual compliance report

The Aspire opening, Job Setup, and Drawing screenshots and the revised CNC rendering guided a comparison with twelve actual application captures. The original machined-spindle illustration is generated artwork displayed inside the application. The accompanying screenshots show actual Qt widgets.

| Area | Comparison |
| --- | --- |
| Opening | The pale-blue rail takes roughly 23% of the window. Startup and help use compact left-aligned icon rows. Recent projects use a transparent list or a short empty state. The brand and product-style spindle artwork are original. |
| Job Setup | A compact panel contains the planar illustration, grouped controls, radio units, color swatches, and five connected datum points. The adjacent canvas shows measured axes, a bounded sheet and a red datum. Thickness, rotary settings and 3D resolution are outside the planar setup. |
| Drawing | Six dense groups use restrained separators. Four workspaces, an active-layer selector, rulers, interactive status and three docked inspectors surround the sheet. Native window chrome and the exact proportions depend on the platform. |
| Context | Captures show the circle, size/rotation rectangle, arc, node mode, layers, aligned dimension and curve inspector. Advanced creation methods and inspectors remain pending. |
| Icons | Qt stock assets were considered for file operations. Original Qt rendering was selected for visual consistency across file and CAD controls. The contact sheet shows all 73 exports at toolbar and inspection sizes. Disabled commands remain visible. |
| Spoke | The dimensioned image uses illustrative geometry. The separate DXF screenshot shows the supplied 25-segment source. |
| Sizing | Qt application checks ran at 1280 × 800, 1366 × 768, 1920 × 1080, and 2560 × 1440, plus Qt 125% and 150% scaling. Native Windows DPI and maximization remain unverified. |

The application contains no Vectric artwork or third-party icon library. Upstream library notices accompany the Windows distribution.
