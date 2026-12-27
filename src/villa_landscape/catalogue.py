"""BOQ item catalogue. Codes are the contract between design, country packs and private rate files."""

# code: (section, English, Arabic, unit)
ITEMS = {
    "BUILDING_VILLA": ("Building (elemental)", "Complete villa, standard finish, per built-up area", "إنشاء فيلا كاملة تشطيب قياسي - بالمساحة المبنية", "m2"),
    "BUILDING_LUXURY": ("Building (elemental)", "Complete villa or palace, high-end finish, per built-up area", "إنشاء فيلا أو قصر كامل تشطيب فاخر - بالمساحة المبنية", "m2"),
    "SHELL": ("Structure", "Structural shell with materials, per built-up area", "أعمال العظم بالمواد - بالمساحة المبنية", "m2"),
    "TILE_CERAMIC": ("Finishes", "Ceramic tiles", "سيراميك", "m2"),
    "TILE_PORCELAIN": ("Finishes", "Porcelain tiles", "بورسلان", "m2"),
    "MARBLE": ("Finishes", "Natural marble", "رخام طبيعي", "m2"),
    "PARQUET": ("Finishes", "Engineered wood flooring", "باركيه خشب", "m2"),
    "PAINT_INTERIOR": ("Finishes", "Interior paint, three coats", "دهان داخلي ثلاثة أوجه", "m2"),
    "WALLPAPER": ("Finishes", "Wallpaper", "ورق جدران", "m2"),
    "SKIRTING": ("Finishes", "Skirting", "نعلات (وزر)", "m"),
    "GYPSUM_FLAT": ("Finishes", "Flat gypsum board ceiling", "سقف جبس بورد مستوي", "m2"),
    "GYPSUM_DECOR": ("Finishes", "Decorative gypsum ceiling", "سقف جبس ديكوري", "m2"),
    "FACADE_PAINT": ("Finishes", "Textured exterior paint on render", "دهان خارجي بروفايل على لياسة", "m2"),
    "FACADE_STONE": ("Finishes", "Natural stone facade cladding", "تكسية واجهات حجر طبيعي", "m2"),
    "FACADE_PORCELAIN": ("Finishes", "Porcelain facade cladding", "تكسية واجهات بورسلان", "m2"),
    "WINDOW_UPVC": ("Finishes", "uPVC double-glazed windows", "نوافذ uPVC زجاج مزدوج", "m2"),
    "WINDOW_ALUMINIUM": ("Finishes", "Thermal-break aluminium double-glazed windows", "نوافذ ألمنيوم عازل زجاج مزدوج", "m2"),
    "DOOR_WPC": ("Finishes", "Interior WPC door", "باب داخلي WPC", "no"),
    "DOOR_VENEER": ("Finishes", "Interior veneered door", "باب داخلي قشرة خشب", "no"),
    "DOOR_SOLID": ("Finishes", "Interior solid wood door", "باب داخلي خشب صلب", "no"),
    "DOOR_MAIN": ("Finishes", "Main entrance door", "باب رئيسي", "no"),
    "WATERPROOF_WET": ("Finishes", "Waterproofing to wet areas", "عزل مائي للحمامات والمناطق الرطبة", "m2"),
    "ROOF_INSULATION": ("Finishes", "Roof waterproofing and thermal insulation", "عزل مائي وحراري للسطح", "m2"),
    "KITCHEN_CABINETS": ("Finishes", "Kitchen cabinets without appliances", "مطبخ بدون أجهزة", "no"),
    "AC_SPLIT_12": ("HVAC", "Wall split unit 12,000 BTU/h nominal", "مكيف سبليت 12,000 وحدة", "no"),
    "AC_SPLIT_18": ("HVAC", "Wall split unit 18,000 BTU/h nominal", "مكيف سبليت 18,000 وحدة", "no"),
    "AC_SPLIT_24": ("HVAC", "Wall split unit 24,000 BTU/h nominal", "مكيف سبليت 24,000 وحدة", "no"),
    "AC_DUCTED_TR": ("HVAC", "Concealed ducted split system, nominal capacity", "تكييف كونسيلد مخفي - بالطن الاسمي", "TR"),
    "FAN_EXHAUST": ("HVAC", "Exhaust fan", "مروحة شفط", "no"),
    "LIGHT_INDOOR": ("Electrical", "Indoor lighting point", "نقطة إنارة داخلية", "no"),
    "SOCKET": ("Electrical", "Socket outlet 13 A", "مقبس كهرباء 13 أمبير", "no"),
    "DB_FINAL": ("Electrical", "Final distribution board", "لوحة توزيع فرعية", "no"),
    "DB_MAIN": ("Electrical", "Main distribution board", "لوحة توزيع رئيسية", "no"),
    "BREAKER": ("Electrical", "Outgoing circuit breaker", "قاطع خروج", "no"),
    "EARTHING": ("Electrical", "Earthing system", "نظام تأريض", "no"),
    "SANITARY_BATH": ("Plumbing", "Bathroom set: WC, basin, shower, mixers", "طقم حمام: مرحاض ومغسلة ودش وخلاطات", "no"),
    "SANITARY_WC": ("Plumbing", "Guest WC set: WC and basin", "طقم دورة مياه: مرحاض ومغسلة", "no"),
    "SINK": ("Plumbing", "Sink with mixer", "حوض غسيل مع خلاط", "no"),
    "WATER_HEATER": ("Plumbing", "Electric water heater", "سخان مياه كهربائي", "no"),
    "PIPE_PPR": ("Plumbing", "PPR water pipe with fittings (allowance)", "مواسير PPR مياه مع القطع (تقديري)", "m"),
    "PIPE_DRAIN": ("Plumbing", "uPVC drainage pipe with fittings (allowance)", "مواسير صرف uPVC مع القطع (تقديري)", "m"),
    "TANK_WATER_M3": ("Plumbing", "Domestic water storage", "خزان مياه منزلي", "m3"),
    "PUMP_BOOSTER": ("Plumbing", "Domestic booster pump set", "مضخة رفع وضغط منزلية", "no"),
    "BOUNDARY_WALL": ("External", "Boundary wall", "سور خارجي", "m"),
    "PAVING_STONE": ("Hardscape", "Natural stone paving, supply and install", "رصف حجر طبيعي - توريد وتركيب", "m2"),
    "PAVING_INTERLOCK": ("Hardscape", "Interlock paving, supply and install", "رصف إنترلوك - توريد وتركيب", "m2"),
    "TURF_NATURAL": ("Softscape", "Natural turf including soil preparation", "نجيل طبيعي شامل تجهيز التربة", "m2"),
    "GRASS_ARTIFICIAL": ("Softscape", "Artificial grass including base", "عشب صناعي شامل التأسيس", "m2"),
    "PLANTING_BED": ("Softscape", "Planting bed: shrubs/groundcover and planting soil", "أحواض زراعة: شجيرات ومغطيات تربة شامل التربة الزراعية", "m2"),
    "TREE_SMALL": ("Softscape", "Small tree", "شجرة صغيرة", "no"),
    "LIGHT_POINT": ("Lighting", "Garden light point", "نقطة إنارة حدائق", "no"),
    "IRR_SPRAY_SYSTEM": ("Irrigation (elemental)", "Automatic sprinkler system, measured on lawn area", "شبكة رشاشات أوتوماتيكية - بمساحة المسطح", "m2"),
    "IRR_DRIP_SYSTEM": ("Irrigation (elemental)", "Drip system, measured on planted area", "شبكة ري بالتنقيط - بمساحة الأحواض", "m2"),
    "IRR_BUBBLER": ("Irrigation (detailed)", "Tree bubbler", "ببلر أشجار", "no"),
    "IRR_SPRAY_HEAD": ("Irrigation (detailed)", "Pop-up spray head", "رشاش بوب أب", "no"),
    "IRR_ROTOR_HEAD": ("Irrigation (detailed)", "Rotor head", "رشاش دوار", "no"),
    "IRR_DRIPLINE_16": ("Irrigation (detailed)", "Pressure-compensating dripline 16 mm", "خط تنقيط 16 مم معادل للضغط", "m"),
    "IRR_VALVE": ("Irrigation (detailed)", "Solenoid valve with box", "محبس كهربائي مع غرفة", "no"),
    "IRR_CONTROLLER": ("Irrigation (detailed)", "Irrigation controller", "وحدة تحكم ري", "no"),
    "IRR_FILTER": ("Irrigation (detailed)", "Main filter", "فلتر رئيسي", "no"),
    "IRR_PUMP": ("Irrigation (plant)", "Irrigation pump set to the stated duty", "مجموعة ضخ حسب نقطة التشغيل المذكورة", "no"),
    "IRR_TANK_M3": ("Irrigation (plant)", "Irrigation water storage", "خزان مياه ري", "m3"),
}
PIPE_DN = (20, 25, 32, 40, 50, 63, 75, 90, 110, 125, 160, 200)
for _dn in PIPE_DN:
    ITEMS[f"IRR_PIPE_HDPE_{_dn}"] = ("Irrigation (detailed)", f"HDPE PE100 PN10 pipe DN{_dn} including trench and fittings",
                                      f"ماسورة HDPE PE100 PN10 قطر {_dn} مم شامل الحفر والقطع", "m")

CABLE_MM2 = (1.5, 2.5, 4, 6, 10, 16, 25, 35, 50, 70, 95, 120, 150, 185, 240)
for _a in CABLE_MM2:
    _c = str(_a).replace(".", "_")
    if _a <= 25:
        ITEMS[f"WIRE_CU_{_c}"] = ("Electrical", f"Copper wire 1C x {_a} mm2 in conduit", f"سلك نحاس 1×{_a} مم2 داخل مواسير", "m")
    if _a >= 6:
        ITEMS[f"CABLE_CU_4C_{_c}"] = ("Electrical", f"Copper cable 4C x {_a} mm2 with earth", f"كابل نحاس 4×{_a} مم2 مع التأريض", "m")

# Each group can be priced per m2 or per component, never both.
GROUPS = {
    "irrigation": ({"IRR_SPRAY_SYSTEM", "IRR_DRIP_SYSTEM"}, {"Irrigation (detailed)"}),
    "building": ({"BUILDING_VILLA", "BUILDING_LUXURY"}, {"Structure", "Finishes", "HVAC", "Electrical", "Plumbing"}),
}


def group_of(code):
    """(group, 'elemental' | 'detailed') or (None, None)."""
    for g, (elem, sections) in GROUPS.items():
        if code in elem:
            return g, "elemental"
        if ITEMS[code][0] in sections:
            return g, "detailed"
    return None, None
