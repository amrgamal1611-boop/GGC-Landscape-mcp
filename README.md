# GGC-Landscape-mcp

**by Gulf Gardens Company** · أداة مجانية الاستخدام للمهندسين والمقاولين

An MCP server for **villas, palaces and small gardens**. Give your AI assistant a plot and a country; it returns a concept layout,
irrigation network, cooling and electrical loads, a bilingual BOQ and a sourced price range. The AI holds the conversation; tested code does the arithmetic.

خادم MCP متخصص في **الفيلات والقصور والحدائق الصغيرة**: توزيع مبدئي، لاندسكيب، شبكة ري، أحمال تكييف وكهرباء، جداول كميات، وتسعير باختيار الدولة فقط. [الدليل المصور](docs/GGC-Landscape-mcp-Guide-AR-EN.pdf) · [خطة التدريب](docs/TRAINING_AR.md)

![Concept plan · المخطط المبدئي](docs/images/04-plan.png)

![BOQ · جدول الكميات](docs/images/05-boq.png)

## Install on Windows · التثبيت على ويندوز

**Illustrated guide in Arabic and English: [PDF](docs/GGC-Landscape-mcp-Guide-AR-EN.pdf) · الدليل المصور بالعربية والإنجليزية**

| | English | العربية |
|:-:|---|---|
| **1** | Install [Claude Desktop](https://claude.ai/download), sign in and open it once. | <div dir="rtl">ثبّت Claude Desktop وسجّل الدخول وافتحه مرة واحدة.</div> |
| **2** | Download `GGC-Landscape-mcp-Setup.exe` from [Releases](https://github.com/amrgamal1611-boop/GGC-Landscape-mcp/releases/latest). | <div dir="rtl">نزّل ملف التثبيت من صفحة الإصدارات.</div> |
| **3** | If Windows shows a warning, check the file against the SHA-256 on the release page, then choose *More info* and *Run anyway*. The file is not digitally signed yet. | <div dir="rtl">إذا ظهر تحذير من ويندوز فتأكد من مصدر الملف، ثم اختر More info وبعدها Run anyway. الملف غير موقّع رقميًا حتى الآن.</div> |
| **4** | Press **Install**. No Python or administrator rights are needed. | <div dir="rtl">اضغط «تثبيت». لا تحتاج إلى Python أو صلاحيات المسؤول.</div> |
| **5** | Quit Claude Desktop from its tray icon, then open it again. | <div dir="rtl">أغلق Claude Desktop من أيقونته بجوار الساعة، ثم افتحه.</div> |

| Download · التنزيل | Install · التثبيت | Done · الاكتمال |
|:-:|:-:|:-:|
| <img src="docs/images/01-download.png" width="380"> | <img src="docs/images/02-install.png" width="250"> | <img src="docs/images/03-done.png" width="280"> |

The setup adds one entry to the Claude Desktop settings, saves a copy of the old settings beside them, and can be removed from Windows *Installed apps*.

## Install with uv (Windows, macOS, Linux)

Needs [uv](https://docs.astral.sh/uv/) and Git. In Claude Desktop: Settings > Developer > Edit Config.

```json
{
  "mcpServers": {
    "GGC-Landscape-mcp": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/amrgamal1611-boop/GGC-Landscape-mcp@v0.1.2", "villa-landscape-mcp"]
    }
  }
}
```

Restart the app, then ask: *"Design a 20 x 30 m villa in Dammam, two floors, four bedrooms, and price it for Saudi Arabia."*

## Tools

| Tool | Purpose |
|---|---|
| `villa_create_project` | Rooms (automatic or exact), landscape, irrigation, HVAC, electrical, plumbing, finishes, unpriced BOQ |
| `villa_material_questions` | Bilingual material choices to discuss, with the automatic choice for each grade |
| `villa_revise_project` | Apply changes, keep the old revision, show quantity differences |
| `villa_price_project` | Price by country; Excel BOQ with live formulas and rate sources |
| `villa_price_boq` | Price quantities measured elsewhere |
| `villa_export_map` | Place the plan on Google Maps / Earth (KMZ), muted or satellite colours |
| `villa_cad_script` | AutoCAD, SketchUp or Revit script for [OmniBridge MCP](https://github.com/ayoubmep/omnibridge-mcp) |
| `villa_export_blocks` | DXF library of 38 original planting and irrigation symbols ([download](docs/villa-landscape-blocks.dxf)) |
| `villa_list_irrigation_products` | Hunter and Rain Bird product families, matched to the CAD blocks |
| `villa_export_rates_template` | CSV for your own private rates |
| `villa_get_peak_eto`, `villa_calculate_pipe` | FAO-56 ETo from NASA POWER data; pipe sizing |
| `villa_list_countries`, `villa_list_items`, `villa_list_blocks`, `villa_about` | Reference, blocks, version and updates |

## Settings (environment variables)

| Variable | Use |
|---|---|
| `VILLA_MCP_OUTPUT` | Output folder (default `~/villa-landscape-output`) |
| `VILLA_MCP_RATES` | Your private rates CSV. It stays on your computer |
| `VILLA_MCP_BLOCKS` | DXF library whose blocks replace the built-in symbols |
| `VILLA_MCP_COMPANY` | Your company name on the BOQ |
| `VILLA_MCP_REPOSITORY` | `owner/name`, for the update check |

## Which programs you need

| Program | Needed? | Use |
|---|---|---|
| Claude Desktop | **Required** | The tool runs inside it |
| Excel | Recommended | Opens the BOQ |
| AutoCAD | Optional | Opens `plan.dxf` directly. With OmniBridge, Claude draws in it live |
| SketchUp or Revit | Optional | With [OmniBridge MCP](https://github.com/ayoubmep/omnibridge-mcp), Claude builds the 3D massing model |
| V-Ray or Blender | Optional | Render the 3D model yourself. The tool does not render yet |
| EPANET | Optional | Independent check of the network. The tool has its own hydraulic calculation and does not export EPANET files yet |

Rendering and EPANET export are planned for the next release.

Hunter and Rain Bird are trademarks of their owners. This project is not affiliated with them. Product names are listed for selection only.

## Feedback

This is a trial release. Report problems and ideas in [Issues](https://github.com/amrgamal1611-boop/GGC-Landscape-mcp/issues). Do not post client names, private rates or project files there.

## How it calculates

- **Irrigation:** head-to-head layout, matched precipitation, Hazen-Williams, Christiansen factor, 20% zone pressure limit, routing around the building, shifts within the watering window, pump duty.
- **Cooling:** steady peak per room: envelope, sun, people, lights, equipment, fresh air. Default U-values are the SBC 602 zone 1 maxima (wall 0.342, roof 0.202, window 2.668 W/m2K).
- **Electrical:** circuits by room, phase balancing, breakers, copper sizes by rating and voltage drop (IEC 60364-5-52 method B1, PVC, with derating).
- **Prices:** every public rate has a link and a check date. A missing rate shows as `UNPRICED`; it is never guessed. The building and the irrigation are each priced per m2 or per component, never both.

| Country | Currency | VAT | Public rates |
|---|---|---|---|
| Saudi Arabia | SAR | 15% | 19 |
| UAE | AED | 5% | 10 |
| Egypt | EGP | 14% | 2 |
| Bahrain, Oman, Qatar, Kuwait | BHD, OMR, QAR, KWD | 10%, 5%, 0, 0 | none yet: add your CSV |

## Limits

Concept stage only. Rooms are area blocks, the site is a flat rectangle, there is no structural design, and drainage and plumbing routes are allowances.
Public rates are retail ranges, not quotations. Licensed engineers must develop and check everything before permit, tender or construction.
The NASA data request and the CAD scripts have not been run live by the authors yet (see `docs/STATUS.md`).

## Contribute

Rates with a public link and date are the most useful contribution: edit `src/villa_landscape/countries/*.json` and open a pull request.
Do not send confidential quotations or CAD blocks you do not own. Run `pip install -e ".[dev]" && pytest` first.

## About · نبذة

**Gulf Gardens Company** (Eastern Province, Saudi Arabia, est. 2025) carries out landscape, hardscape, irrigation, lighting and maintenance works. Our aim with this tool is to make technical office work easier and faster, so that teams in companies and institutions perform better.

**جلف غاردنز** شركة مقاولات سعودية تأسست عام 2025 في المنطقة الشرقية، تعمل في تنسيق المواقع والأعمال الصلبة والري والإنارة والصيانة. هدفنا من الأداة تسهيل وتسريع أعمال المكتب الفني، لتنعكس على أداء فرق العمل في الشركات والمؤسسات.

**Developer · المطوّر:** Eng. Amr Gamal, PMP®, General Manager · المهندس عمرو جمال، المدير العام

## Licence · الترخيص

[**PolyForm Perimeter License 1.0.1**](LICENSE.md) · © 2026 Gulf Gardens Company. The English licence text is binding · النص الإنجليزي هو المُلزم.

| You may · يحق لك | You may not · لا يحق لك |
|---|---|
| Use it free of charge, also in paid projects<div dir="rtl">استخدامها مجانًا حتى في المشاريع المدفوعة</div> | Offer others a product that competes with it<div dir="rtl">تقديم منتج منافس لها</div> |
| Change and share it with the licence and copyright notice<div dir="rtl">تعديلها ومشاركتها مع الترخيص وإشعار الحقوق</div> | Use the Gulf Gardens name or logo on a modified version ([NOTICE](NOTICE))<div dir="rtl">استخدام اسم الشركة أو شعارها على نسخة معدلة</div> |

Files that you produce are yours. This is source-available, not an OSI open-source licence.
