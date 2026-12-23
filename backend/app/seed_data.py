"""Demo dataset for AutoParts Hub.

All prices are in INR. Purchase price is admin-only; selling price is public.
`stock` values intentionally include low-stock and out-of-stock items so the
admin dashboard and chatbot can demonstrate those cases.
"""
from typing import Any, Dict, List, Tuple

HERO = "Hero"
HONDA = "Honda"
BAJAJ = "Bajaj"
TVS = "TVS"
RE = "Royal Enfield"
YAMAHA = "Yamaha"
SUZUKI = "Suzuki"
MARUTI = "Maruti Suzuki"

# ---------------------------------------------------------------------------
# Categories (icon names are mapped to icons on the frontend)
# ---------------------------------------------------------------------------
CATEGORIES: List[Dict[str, str]] = [
    {"name": "Engine Oil", "icon": "droplet", "description": "4-stroke engine oils for bikes, scooters and cars"},
    {"name": "Oil Filter", "icon": "filter", "description": "Genuine and OEM replacement oil filters"},
    {"name": "Air Filter", "icon": "wind", "description": "Air filters and air cleaners"},
    {"name": "Brake Shoe", "icon": "disc", "description": "Drum brake shoes for motorcycles and scooters"},
    {"name": "Brake Pad", "icon": "disc", "description": "Disc brake pads for bikes and cars"},
    {"name": "Clutch Plate", "icon": "clutch", "description": "Clutch plate kits, clutch shoes and assemblies"},
    {"name": "Spark Plug", "icon": "zap", "description": "Copper, nickel and iridium spark plugs"},
    {"name": "Chain Sprocket", "icon": "link", "description": "Chain and sprocket kits"},
    {"name": "Battery", "icon": "battery", "description": "Maintenance-free batteries for two-wheelers and cars"},
    {"name": "Tyre", "icon": "tyre", "description": "Tubeless tyres for bikes, scooters and cars"},
    {"name": "Headlight", "icon": "light", "description": "Headlight assemblies and lamps"},
    {"name": "Indicator", "icon": "light", "description": "Turn signal / indicator sets"},
    {"name": "Rear View Mirror", "icon": "mirror", "description": "Rear view mirror sets"},
    {"name": "Shock Absorber", "icon": "spring", "description": "Rear shock absorbers and suspension parts"},
    {"name": "Horn", "icon": "horn", "description": "12V horns for bikes and cars"},
    {"name": "Cable", "icon": "cable", "description": "Clutch, brake and accelerator cables"},
    {"name": "Silencer", "icon": "exhaust", "description": "Exhaust mufflers and silencers"},
    {"name": "Handle Grip", "icon": "grip", "description": "Handlebar grips and grip sets"},
    {"name": "Seat Cover", "icon": "seat", "description": "Seat covers for bikes, scooters and cars"},
    {"name": "Speedometer", "icon": "gauge", "description": "Speedometer and meter assemblies"},
    {"name": "Piston Kit", "icon": "piston", "description": "Piston kits with rings and pins"},
    {"name": "Mudguard", "icon": "shield", "description": "Front and rear mudguards"},
    {"name": "Wiper Blade", "icon": "wiper", "description": "Car wiper blades"},
]

# ---------------------------------------------------------------------------
# Vehicles: canonical (company, model) pairs + short aliases customers type.
# The NLU builds its alias map from these + whatever exists in the DB.
# ---------------------------------------------------------------------------
VEHICLES: List[Dict[str, Any]] = [
    {"company": HERO, "model": "Splendor Plus", "aliases": ["splendor", "splender", "splendor plus", "splendor+"]},
    {"company": HERO, "model": "HF Deluxe", "aliases": ["hf deluxe", "hf delux", "hf"]},
    {"company": HERO, "model": "Passion Pro", "aliases": ["passion", "passion pro", "passion plus"]},
    {"company": HERO, "model": "Glamour", "aliases": ["glamour", "glamor"]},
    {"company": HONDA, "model": "Activa 6G", "aliases": ["activa", "activa 6g", "activa6g", "active", "activa 5g"]},
    {"company": HONDA, "model": "Shine 125", "aliases": ["shine", "shine 125", "cb shine"]},
    {"company": HONDA, "model": "Unicorn 160", "aliases": ["unicorn", "unicorn 160"]},
    {"company": HONDA, "model": "SP 125", "aliases": ["sp 125", "sp125"]},
    {"company": BAJAJ, "model": "Pulsar 150", "aliases": ["pulsar", "pulsar 150", "pulser", "pulsar150"]},
    {"company": BAJAJ, "model": "Pulsar NS200", "aliases": ["ns200", "ns 200", "pulsar ns", "pulsar ns200", "pulsar 200"]},
    {"company": BAJAJ, "model": "Platina 110", "aliases": ["platina", "platina 110"]},
    {"company": BAJAJ, "model": "Avenger 220", "aliases": ["avenger", "avenger 220"]},
    {"company": TVS, "model": "Apache RTR 160", "aliases": ["apache", "apache rtr", "apache rtr 160", "apachi", "rtr 160", "rtr"]},
    {"company": TVS, "model": "Jupiter 110", "aliases": ["jupiter", "jupiter 110"]},
    {"company": TVS, "model": "Ntorq 125", "aliases": ["ntorq", "n torq", "ntorq 125", "torq"]},
    {"company": TVS, "model": "Raider 125", "aliases": ["raider", "raider 125"]},
    {"company": TVS, "model": "XL100", "aliases": ["xl100", "xl 100", "tvs xl"]},
    {"company": RE, "model": "Classic 350", "aliases": ["classic 350", "classic", "classic350", "re classic"]},
    {"company": RE, "model": "Bullet 350", "aliases": ["bullet", "bullet 350", "re bullet"]},
    {"company": RE, "model": "Hunter 350", "aliases": ["hunter", "hunter 350"]},
    {"company": RE, "model": "Meteor 350", "aliases": ["meteor", "meteor 350"]},
    {"company": YAMAHA, "model": "FZ-S FI", "aliases": ["fz", "fz s", "fz-s", "fzs", "fz s fi", "fz fi"]},
    {"company": YAMAHA, "model": "MT-15", "aliases": ["mt 15", "mt15", "mt-15"]},
    {"company": YAMAHA, "model": "R15 V4", "aliases": ["r15", "r 15", "r15 v4", "r15v4"]},
    {"company": YAMAHA, "model": "Fascino 125", "aliases": ["fascino", "fascino 125"]},
    {"company": SUZUKI, "model": "Access 125", "aliases": ["access", "access 125"]},
    {"company": SUZUKI, "model": "Burgman Street", "aliases": ["burgman", "burgman street"]},
    {"company": SUZUKI, "model": "Gixxer 150", "aliases": ["gixxer", "gixer", "gixxer 150"]},
    {"company": MARUTI, "model": "Swift", "aliases": ["swift", "maruti swift"]},
    {"company": MARUTI, "model": "Alto K10", "aliases": ["alto", "alto k10"]},
    {"company": MARUTI, "model": "Baleno", "aliases": ["baleno"]},
    {"company": MARUTI, "model": "Brezza", "aliases": ["brezza", "vitara brezza"]},
]


def V(company: str, model: str, year_from: int = 2015, year_to: int = 2026, note: str = "Verified fitment") -> Tuple:
    return (company, model, year_from, year_to, note)


def P(
    name: str,
    part_number: str,
    brand: str,
    category: str,
    compat: List[Tuple],
    purchase_price: int,
    selling_price: int,
    stock: int,
    description: str,
    min_stock_alert: int = 5,
) -> Dict[str, Any]:
    return {
        "name": name,
        "part_number": part_number,
        "brand": brand,
        "category": category,
        "compat": compat,
        "purchase_price": purchase_price,
        "selling_price": selling_price,
        "stock": stock,
        "min_stock_alert": min_stock_alert,
        "description": description,
    }


SPLENDOR = V(HERO, "Splendor Plus", 2010)
HF = V(HERO, "HF Deluxe", 2010)
PASSION = V(HERO, "Passion Pro", 2012)
GLAMOUR = V(HERO, "Glamour", 2014)
ACTIVA = V(HONDA, "Activa 6G", 2020)
SHINE = V(HONDA, "Shine 125", 2015)
UNICORN = V(HONDA, "Unicorn 160", 2016)
SP125 = V(HONDA, "SP 125", 2020)
PULSAR = V(BAJAJ, "Pulsar 150", 2012)
NS200 = V(BAJAJ, "Pulsar NS200", 2017)
PLATINA = V(BAJAJ, "Platina 110", 2015)
AVENGER = V(BAJAJ, "Avenger 220", 2015)
APACHE = V(TVS, "Apache RTR 160", 2016)
JUPITER = V(TVS, "Jupiter 110", 2016)
NTORQ = V(TVS, "Ntorq 125", 2018)
RAIDER = V(TVS, "Raider 125", 2021)
XL100 = V(TVS, "XL100", 2015)
CLASSIC = V(RE, "Classic 350", 2014)
BULLET = V(RE, "Bullet 350", 2014)
HUNTER = V(RE, "Hunter 350", 2022)
METEOR = V(RE, "Meteor 350", 2021)
FZ = V(YAMAHA, "FZ-S FI", 2017)
MT15 = V(YAMAHA, "MT-15", 2019)
R15 = V(YAMAHA, "R15 V4", 2021)
FASCINO = V(YAMAHA, "Fascino 125", 2018)
ACCESS = V(SUZUKI, "Access 125", 2016)
BURGMAN = V(SUZUKI, "Burgman Street", 2018)
GIXXER = V(SUZUKI, "Gixxer 150", 2016)
SWIFT = V(MARUTI, "Swift", 2015)
ALTO = V(MARUTI, "Alto K10", 2015)
BALENO = V(MARUTI, "Baleno", 2016)
BREZZA = V(MARUTI, "Brezza", 2016)

PRODUCTS: List[Dict[str, Any]] = [
    # ------------------------------------------------------------------ Engine Oil
    P("Hero 4T Plus 20W-40 Engine Oil (1L)", "AP-OIL-1001", "Hero", "Engine Oil",
      [SPLENDOR, HF, PASSION, GLAMOUR], 310, 395, 48,
      "Genuine Hero 4T Plus 20W-40 engine oil for 4-stroke motorcycles. 1 litre pack."),
    P("Honda 4-Stroke 10W-30 Engine Oil (1L)", "AP-OIL-1002", "Honda", "Engine Oil",
      [ACTIVA, SHINE, UNICORN, SP125], 360, 445, 36,
      "Genuine Honda 4-stroke 10W-30 engine oil, ideal for scooters and 125cc bikes. 1 litre pack."),
    P("Motul 3000 4T 20W-40 Engine Oil (1L)", "AP-OIL-1003", "Motul", "Engine Oil",
      [SPLENDOR, PULSAR, APACHE, FZ, GIXXER], 390, 480, 30,
      "Motul 3000 4T mineral engine oil, 20W-40 grade. 1 litre pack."),
    P("Castrol Activ 4T 20W-50 Engine Oil (1L)", "AP-OIL-1004", "Castrol", "Engine Oil",
      [CLASSIC, BULLET, HUNTER, METEOR], 420, 520, 22,
      "Castrol Activ 4T 20W-50 engine oil for Royal Enfield 350cc motorcycles. 1 litre pack."),
    P("Bajaj Genuine 20W-50 Engine Oil (1L)", "AP-OIL-1005", "Bajaj", "Engine Oil",
      [PULSAR, NS200, PLATINA, AVENGER], 330, 410, 26,
      "Genuine Bajaj 20W-50 engine oil for Pulsar, Platina and Avenger. 1 litre pack."),
    P("TVS Sport 4T 20W-40 Engine Oil (1L)", "AP-OIL-1006", "TVS", "Engine Oil",
      [APACHE, JUPITER, NTORQ, RAIDER, XL100], 300, 385, 32,
      "Genuine TVS Sport 4T 20W-40 engine oil. 1 litre pack."),
    P("Yamaha Genuine 10W-40 Engine Oil (1L)", "AP-OIL-1007", "Yamaha", "Engine Oil",
      [FZ, MT15, R15, FASCINO], 370, 455, 18,
      "Genuine Yamaha 10W-40 semi-synthetic engine oil. 1 litre pack."),
    P("Maruti Suzuki Genuine 0W-20 Engine Oil (3.5L)", "AP-OIL-1008", "Maruti Suzuki", "Engine Oil",
      [SWIFT, ALTO, BALENO, BREZZA], 1250, 1490, 12,
      "Genuine Maruti Suzuki 0W-20 full synthetic engine oil for petrol cars. 3.5 litre pack."),
    P("Shell Helix HX7 10W-40 Engine Oil (3.5L)", "AP-OIL-1009", "Shell", "Engine Oil",
      [SWIFT, ALTO, BALENO, BREZZA], 1100, 1340, 9,
      "Shell Helix HX7 10W-40 semi-synthetic engine oil for petrol cars. 3.5 litre pack."),

    # ------------------------------------------------------------------ Oil Filter
    P("Hero Genuine Oil Filter", "AP-OFL-1010", "Hero", "Oil Filter",
      [SPLENDOR, HF, PASSION, GLAMOUR], 65, 95, 60,
      "Genuine Hero oil filter for 100cc-125cc motorcycles."),
    P("Honda Genuine Oil Filter", "AP-OFL-1011", "Honda", "Oil Filter",
      [ACTIVA, SHINE, UNICORN, SP125], 80, 120, 45,
      "Genuine Honda oil filter for Activa, Shine, Unicorn and SP 125."),
    P("Bajaj Genuine Oil Filter", "AP-OFL-1012", "Bajaj", "Oil Filter",
      [PULSAR, NS200, PLATINA, AVENGER], 75, 110, 38,
      "Genuine Bajaj oil filter for Pulsar, Platina and Avenger."),
    P("TVS Genuine Oil Filter", "AP-OFL-1013", "TVS", "Oil Filter",
      [APACHE, JUPITER, NTORQ, RAIDER], 70, 105, 28,
      "Genuine TVS oil filter for Apache, Jupiter, Ntorq and Raider."),
    P("Yamaha Genuine Oil Filter", "AP-OFL-1014", "Yamaha", "Oil Filter",
      [FZ, MT15, R15, FASCINO], 85, 130, 20,
      "Genuine Yamaha oil filter for FZ, MT-15, R15 and Fascino."),
    P("Maruti Suzuki Genuine Oil Filter", "AP-OFL-1015", "Maruti Suzuki", "Oil Filter",
      [SWIFT, ALTO, BALENO, BREZZA], 180, 240, 16,
      "Genuine Maruti Suzuki oil filter for petrol cars."),

    # ------------------------------------------------------------------ Air Filter
    P("Hero Genuine Air Filter", "AP-AFL-1016", "Hero", "Air Filter",
      [SPLENDOR, HF, PASSION, GLAMOUR], 120, 175, 34,
      "Genuine Hero air filter element for Splendor, HF Deluxe, Passion and Glamour."),
    P("Honda Genuine Air Filter", "AP-AFL-1017", "Honda", "Air Filter",
      [ACTIVA, SHINE, UNICORN, SP125], 140, 195, 27,
      "Genuine Honda air filter element for Activa 6G, Shine, Unicorn and SP 125."),
    P("Bajaj Pulsar 150 Air Filter", "AP-AFL-1018", "Bajaj", "Air Filter",
      [PULSAR, AVENGER], 160, 225, 19,
      "Genuine Bajaj air filter for Pulsar 150 and Avenger 220."),
    P("TVS Apache RTR 160 Air Filter", "AP-AFL-1019", "TVS", "Air Filter",
      [APACHE, RAIDER], 150, 210, 15,
      "Genuine TVS air filter for Apache RTR 160 and Raider 125."),
    P("Yamaha FZ-S FI Air Filter", "AP-AFL-1020", "Yamaha", "Air Filter",
      [FZ, MT15], 165, 235, 13,
      "Genuine Yamaha air filter for FZ-S FI and MT-15."),
    P("Royal Enfield Classic 350 Air Filter", "AP-AFL-1021", "Royal Enfield", "Air Filter",
      [CLASSIC, BULLET, HUNTER, METEOR], 210, 290, 17,
      "Genuine Royal Enfield air filter for Classic 350, Bullet 350, Hunter 350 and Meteor 350."),
    P("Maruti Suzuki Swift Air Filter", "AP-AFL-1022", "Maruti Suzuki", "Air Filter",
      [SWIFT, ALTO, BALENO, BREZZA], 230, 310, 14,
      "Genuine Maruti Suzuki air filter for Swift, Alto K10, Baleno and Brezza."),

    # ------------------------------------------------------------------ Brake Shoe
    P("Hero Splendor Plus Brake Shoe (Rear)", "AP-BSH-1023", "Hero", "Brake Shoe",
      [SPLENDOR, HF, PASSION, GLAMOUR], 115, 175, 42,
      "Rear drum brake shoe set for Hero Splendor Plus, HF Deluxe, Passion Pro and Glamour. Includes 2 shoes and springs."),
    P("Honda Activa 6G Brake Shoe (Rear)", "AP-BSH-1024", "Honda", "Brake Shoe",
      [ACTIVA, SHINE, SP125], 130, 195, 36,
      "Rear drum brake shoe set for Honda Activa 6G, Shine 125 and SP 125."),
    P("Bajaj Pulsar 150 Brake Shoe (Rear)", "AP-BSH-1025", "Bajaj", "Brake Shoe",
      [PULSAR, PLATINA, AVENGER], 140, 210, 24,
      "Rear drum brake shoe set for Bajaj Pulsar 150, Platina 110 and Avenger 220."),
    P("TVS Jupiter 110 Brake Shoe (Rear)", "AP-BSH-1026", "TVS", "Brake Shoe",
      [JUPITER, NTORQ, XL100], 125, 185, 29,
      "Rear drum brake shoe set for TVS Jupiter 110, Ntorq 125 and XL100."),
    P("Hero Glamour Brake Shoe (Rear)", "AP-BSH-1027", "Hero", "Brake Shoe",
      [GLAMOUR, PASSION], 120, 180, 18,
      "Rear drum brake shoe set for Hero Glamour and Passion Pro."),
    P("TVS Apache RTR 160 Brake Shoe (Rear)", "AP-BSH-1028", "TVS", "Brake Shoe",
      [APACHE], 145, 215, 11,
      "Rear drum brake shoe set for TVS Apache RTR 160 (drum variant)."),
    P("Suzuki Access 125 Brake Shoe (Rear)", "AP-BSH-1029", "Suzuki", "Brake Shoe",
      [ACCESS, BURGMAN], 135, 200, 21,
      "Rear drum brake shoe set for Suzuki Access 125 and Burgman Street."),

    # ------------------------------------------------------------------ Brake Pad
    P("Bajaj Pulsar NS200 Front Disc Brake Pad", "AP-BPD-1030", "Bajaj", "Brake Pad",
      [NS200], 210, 310, 16,
      "Front disc brake pad set for Bajaj Pulsar NS200."),
    P("Honda SP 125 / Unicorn 160 Disc Brake Pad", "AP-BPD-1031", "Honda", "Brake Pad",
      [SP125, UNICORN], 200, 295, 14,
      "Front disc brake pad set for Honda SP 125 and Unicorn 160 (disc variant)."),
    P("Yamaha FZ-S FI Disc Brake Pad", "AP-BPD-1032", "Yamaha", "Brake Pad",
      [FZ, MT15, R15], 230, 340, 12,
      "Front disc brake pad set for Yamaha FZ-S FI, MT-15 and R15 V4."),
    P("Royal Enfield Classic 350 Disc Brake Pad", "AP-BPD-1033", "Royal Enfield", "Brake Pad",
      [CLASSIC, BULLET, HUNTER, METEOR], 260, 380, 15,
      "Front disc brake pad set for Royal Enfield Classic 350, Bullet 350, Hunter 350 and Meteor 350."),
    P("TVS Apache RTR 160 Disc Brake Pad", "AP-BPD-1034", "TVS", "Brake Pad",
      [APACHE], 215, 315, 10,
      "Front disc brake pad set for TVS Apache RTR 160 (disc variant)."),
    P("Maruti Suzuki Swift Front Brake Pad", "AP-BPD-1035", "Maruti Suzuki", "Brake Pad",
      [SWIFT, BALENO, BREZZA], 480, 650, 9,
      "Front disc brake pad set for Maruti Suzuki Swift, Baleno and Brezza."),
    P("Suzuki Gixxer 150 Disc Brake Pad", "AP-BPD-1036", "Suzuki", "Brake Pad",
      [GIXXER], 225, 330, 8,
      "Front disc brake pad set for Suzuki Gixxer 150."),

    # ------------------------------------------------------------------ Clutch Plate
    P("Hero Splendor Plus Clutch Plate Kit", "AP-CLP-1037", "Hero", "Clutch Plate",
      [SPLENDOR, HF, PASSION, GLAMOUR], 420, 590, 22,
      "Clutch plate kit with friction plates, pressure plate and springs for Hero Splendor Plus, HF Deluxe, Passion Pro and Glamour."),
    P("Honda Activa 6G Clutch Shoe Assembly (CVT)", "AP-CLP-1038", "Honda", "Clutch Plate",
      [ACTIVA], 520, 720, 16,
      "CVT clutch shoe assembly for Honda Activa 6G."),
    P("Bajaj Pulsar 150 Clutch Plate Kit", "AP-CLP-1039", "Bajaj", "Clutch Plate",
      [PULSAR, AVENGER], 480, 660, 15,
      "Clutch plate kit for Bajaj Pulsar 150 and Avenger 220."),
    P("TVS Apache RTR 160 Clutch Plate Kit", "AP-CLP-1040", "TVS", "Clutch Plate",
      [APACHE, RAIDER], 460, 640, 12,
      "Clutch plate kit for TVS Apache RTR 160 and Raider 125."),
    P("Yamaha FZ-S FI Clutch Plate Kit", "AP-CLP-1041", "Yamaha", "Clutch Plate",
      [FZ], 500, 690, 9,
      "Clutch plate kit for Yamaha FZ-S FI."),
    P("Royal Enfield Classic 350 Clutch Plate Kit", "AP-CLP-1042", "Royal Enfield", "Clutch Plate",
      [CLASSIC, BULLET, HUNTER, METEOR], 780, 1050, 10,
      "Clutch plate kit for Royal Enfield 350cc motorcycles."),
    P("Maruti Suzuki Swift Clutch Plate Kit", "AP-CLP-1043", "Maruti Suzuki", "Clutch Plate",
      [SWIFT, ALTO, BALENO], 1850, 2450, 6,
      "Clutch plate kit for Maruti Suzuki Swift, Alto K10 and Baleno (petrol)."),

    # ------------------------------------------------------------------ Spark Plug
    P("Bosch Spark Plug (Hero Splendor Plus)", "AP-SPK-1044", "Bosch", "Spark Plug",
      [SPLENDOR, HF, PASSION, GLAMOUR, PLATINA], 85, 135, 70,
      "Bosch copper-core spark plug for Hero 100cc-125cc motorcycles and Bajaj Platina."),
    P("NGK Spark Plug (Honda Activa 6G)", "AP-SPK-1045", "NGK", "Spark Plug",
      [ACTIVA, SHINE, UNICORN, SP125, JUPITER, ACCESS], 95, 150, 55,
      "NGK spark plug for Honda Activa 6G, Shine, Unicorn, SP 125, TVS Jupiter and Suzuki Access."),
    P("NGK Iridium Spark Plug (Pulsar 150 / NS200)", "AP-SPK-1046", "NGK", "Spark Plug",
      [PULSAR, NS200, AVENGER], 320, 450, 20,
      "NGK iridium spark plug for Bajaj Pulsar 150, Pulsar NS200 and Avenger 220."),
    P("NGK Spark Plug (Apache RTR 160 / Raider 125)", "AP-SPK-1047", "NGK", "Spark Plug",
      [APACHE, RAIDER, NTORQ], 100, 155, 30,
      "NGK spark plug for TVS Apache RTR 160, Raider 125 and Ntorq 125."),
    P("NGK Spark Plug (Royal Enfield Classic 350)", "AP-SPK-1048", "NGK", "Spark Plug",
      [CLASSIC, BULLET, HUNTER, METEOR], 140, 205, 26,
      "NGK spark plug for Royal Enfield Classic 350, Bullet 350, Hunter 350 and Meteor 350."),
    P("Bosch Spark Plug (Yamaha FZ-S FI / R15)", "AP-SPK-1049", "Bosch", "Spark Plug",
      [FZ, MT15, R15, FASCINO, GIXXER], 110, 165, 24,
      "Bosch spark plug for Yamaha FZ-S FI, MT-15, R15 V4, Fascino and Suzuki Gixxer 150."),

    # ------------------------------------------------------------------ Chain Sprocket
    P("Hero Splendor Plus Chain Sprocket Kit", "AP-CHN-1050", "Hero", "Chain Sprocket",
      [SPLENDOR, HF, PASSION, GLAMOUR], 620, 860, 14,
      "Complete chain sprocket kit (front sprocket, rear sprocket and 428H chain) for Hero Splendor Plus, HF Deluxe, Passion Pro and Glamour."),
    P("Bajaj Pulsar 150 Chain Sprocket Kit", "AP-CHN-1051", "Bajaj", "Chain Sprocket",
      [PULSAR, AVENGER], 720, 990, 10,
      "Complete chain sprocket kit for Bajaj Pulsar 150 and Avenger 220."),
    P("Honda Shine 125 Chain Sprocket Kit", "AP-CHN-1052", "Honda", "Chain Sprocket",
      [SHINE, SP125, UNICORN], 680, 940, 12,
      "Complete chain sprocket kit for Honda Shine 125, SP 125 and Unicorn 160."),
    P("TVS Apache RTR 160 Chain Sprocket Kit", "AP-CHN-1053", "TVS", "Chain Sprocket",
      [APACHE], 750, 1020, 7,
      "Complete chain sprocket kit for TVS Apache RTR 160."),
    P("Yamaha FZ-S FI Chain Sprocket Kit", "AP-CHN-1054", "Yamaha", "Chain Sprocket",
      [FZ, GIXXER], 780, 1080, 8,
      "Complete chain sprocket kit for Yamaha FZ-S FI and Suzuki Gixxer 150."),
    P("Royal Enfield Classic 350 Chain Sprocket Kit", "AP-CHN-1055", "Royal Enfield", "Chain Sprocket",
      [CLASSIC, BULLET, HUNTER, METEOR], 1250, 1690, 6,
      "Complete chain sprocket kit for Royal Enfield Classic 350, Bullet 350, Hunter 350 and Meteor 350."),

    # ------------------------------------------------------------------ Battery
    P("Exide 2.5Ah Battery (Activa 6G / Jupiter 110)", "AP-BAT-1056", "Exide", "Battery",
      [ACTIVA, JUPITER, FASCINO, ACCESS], 1150, 1490, 12,
      "12V 2.5Ah maintenance-free battery for 110cc-125cc scooters. Exide Xplore range."),
    P("Exide 5Ah Battery (Splendor Plus / Passion Pro)", "AP-BAT-1057", "Exide", "Battery",
      [SPLENDOR, HF, PASSION, GLAMOUR, PLATINA], 1350, 1750, 14,
      "12V 5Ah maintenance-free battery for Hero Splendor Plus, HF Deluxe, Passion Pro, Glamour and Bajaj Platina."),
    P("Amaron 9Ah Battery (Pulsar 150 / Apache RTR 160)", "AP-BAT-1058", "Amaron", "Battery",
      [PULSAR, NS200, APACHE, FZ, GIXXER, RAIDER], 1750, 2250, 9,
      "12V 9Ah maintenance-free battery for 150cc-200cc motorcycles."),
    P("Exide 14Ah Battery (Classic 350 / Bullet 350)", "AP-BAT-1059", "Exide", "Battery",
      [CLASSIC, BULLET, HUNTER, METEOR], 2450, 3100, 6,
      "12V 14Ah maintenance-free battery for Royal Enfield Classic 350, Bullet 350, Hunter 350 and Meteor 350."),
    P("Amaron 35Ah Car Battery (Swift / Baleno / Alto K10)", "AP-BAT-1060", "Amaron", "Battery",
      [SWIFT, ALTO, BALENO], 3900, 4850, 5,
      "12V 35Ah maintenance-free car battery for Maruti Suzuki Swift, Baleno and Alto K10."),
    P("Exide 45Ah Car Battery (Brezza)", "AP-BAT-1061", "Exide", "Battery",
      [BREZZA], 4600, 5690, 3,
      "12V 45Ah maintenance-free car battery for Maruti Suzuki Brezza."),

    # ------------------------------------------------------------------ Tyre
    P("MRF Nylogrip Zapper 90/90-17 Rear Tyre", "AP-TYR-1062", "MRF", "Tyre",
      [PULSAR, FZ, GIXXER, APACHE], 1650, 2100, 10,
      "MRF Nylogrip Zapper tubeless rear tyre, 90/90-17, for 150cc-160cc motorcycles."),
    P("CEAT SecuraDrive 80/100-18 Front Tyre", "AP-TYR-1063", "CEAT", "Tyre",
      [SPLENDOR, HF, PASSION, GLAMOUR], 1250, 1650, 16,
      "CEAT SecuraDrive tubeless front tyre, 80/100-18, for Hero 100cc-125cc motorcycles."),
    P("MRF Zapper 90/90-12 Scooter Tyre", "AP-TYR-1064", "MRF", "Tyre",
      [ACTIVA, JUPITER, ACCESS, FASCINO], 1300, 1720, 18,
      "MRF Zapper tubeless scooter tyre, 90/90-12, for Activa 6G, Jupiter 110, Access 125 and Fascino 125."),
    P("MRF Mogrip Meteor 100/90-17 (Classic 350)", "AP-TYR-1065", "MRF", "Tyre",
      [CLASSIC, BULLET, HUNTER], 2450, 3100, 6,
      "MRF Mogrip Meteor tubeless tyre, 100/90-17, for Royal Enfield Classic 350, Bullet 350 and Hunter 350."),
    P("MRF ZLX 155/80 R13 Car Tyre (Swift / Alto K10)", "AP-TYR-1066", "MRF", "Tyre",
      [SWIFT, ALTO], 3150, 3900, 8,
      "MRF ZLX tubeless car tyre, 155/80 R13, for Maruti Suzuki Swift and Alto K10."),
    P("CEAT Milaze X3 165/80 R14 Car Tyre (Baleno / Brezza)", "AP-TYR-1067", "CEAT", "Tyre",
      [BALENO, BREZZA], 3600, 4450, 5,
      "CEAT Milaze X3 tubeless car tyre, 165/80 R14, for Maruti Suzuki Baleno and Brezza."),

    # ------------------------------------------------------------------ Headlight
    P("Hero Splendor Plus Headlight Assembly", "AP-HLD-1068", "Hero", "Headlight",
      [SPLENDOR, HF, PASSION], 720, 990, 8,
      "Complete headlight assembly (dome, bulb and holder) for Hero Splendor Plus, HF Deluxe and Passion Pro."),
    P("Honda Activa 6G LED Headlight Assembly", "AP-HLD-1069", "Honda", "Headlight",
      [ACTIVA], 1450, 1950, 6,
      "LED headlight assembly for Honda Activa 6G."),
    P("Bajaj Pulsar 150 Headlight Assembly", "AP-HLD-1070", "Bajaj", "Headlight",
      [PULSAR], 980, 1340, 7,
      "Headlight assembly with bulb for Bajaj Pulsar 150."),
    P("Royal Enfield Classic 350 Headlight Assembly", "AP-HLD-1071", "Royal Enfield", "Headlight",
      [CLASSIC, BULLET], 1750, 2350, 5,
      "Headlight assembly for Royal Enfield Classic 350 and Bullet 350."),
    P("Maruti Suzuki Swift Headlight Assembly (Right)", "AP-HLD-1072", "Maruti Suzuki", "Headlight",
      [SWIFT], 3450, 4400, 4,
      "Right-side (driver side) headlight assembly for Maruti Suzuki Swift."),
    P("TVS Jupiter 110 Headlight Assembly", "AP-HLD-1073", "TVS", "Headlight",
      [JUPITER], 890, 1220, 9,
      "Headlight assembly for TVS Jupiter 110."),

    # ------------------------------------------------------------------ Indicator
    P("Hero Splendor Plus Indicator Set (4 pcs)", "AP-IND-1074", "Hero", "Indicator",
      [SPLENDOR, HF, PASSION, GLAMOUR], 260, 380, 20,
      "Set of 4 turn signal indicators with bulbs for Hero Splendor Plus, HF Deluxe, Passion Pro and Glamour."),
    P("Honda Activa 6G Indicator Set (4 pcs)", "AP-IND-1075", "Honda", "Indicator",
      [ACTIVA, SHINE, SP125], 290, 420, 16,
      "Set of 4 turn signal indicators with bulbs for Honda Activa 6G, Shine 125 and SP 125."),
    P("Bajaj Pulsar 150 Indicator Set (4 pcs)", "AP-IND-1076", "Bajaj", "Indicator",
      [PULSAR, NS200, PLATINA, AVENGER], 300, 430, 14,
      "Set of 4 turn signal indicators with bulbs for Bajaj Pulsar 150, Pulsar NS200, Platina 110 and Avenger 220."),

    # ------------------------------------------------------------------ Rear View Mirror
    P("Hero Splendor Plus Rear View Mirror Set", "AP-MIR-1077", "Hero", "Rear View Mirror",
      [SPLENDOR, HF, PASSION, GLAMOUR], 190, 280, 25,
      "Pair of rear view mirrors (left + right) for Hero Splendor Plus, HF Deluxe, Passion Pro and Glamour."),
    P("Honda Activa 6G Rear View Mirror Set", "AP-MIR-1078", "Honda", "Rear View Mirror",
      [ACTIVA, SHINE, SP125], 230, 330, 18,
      "Pair of rear view mirrors (left + right) for Honda Activa 6G, Shine 125 and SP 125."),
    P("Bajaj Pulsar 150 Rear View Mirror Set", "AP-MIR-1079", "Bajaj", "Rear View Mirror",
      [PULSAR, NS200, AVENGER], 240, 350, 13,
      "Pair of rear view mirrors (left + right) for Bajaj Pulsar 150, Pulsar NS200 and Avenger 220."),
    P("TVS Jupiter 110 Rear View Mirror Set", "AP-MIR-1080", "TVS", "Rear View Mirror",
      [JUPITER, NTORQ, ACCESS, BURGMAN], 220, 320, 15,
      "Pair of rear view mirrors (left + right) for TVS Jupiter 110, Ntorq 125, Suzuki Access 125 and Burgman Street."),

    # ------------------------------------------------------------------ Shock Absorber
    P("Hero Splendor Plus Rear Shock Absorber Set", "AP-SHK-1081", "Hero", "Shock Absorber",
      [SPLENDOR, HF, PASSION, GLAMOUR], 880, 1190, 8,
      "Pair of rear shock absorbers for Hero Splendor Plus, HF Deluxe, Passion Pro and Glamour."),
    P("Honda Activa 6G Rear Shock Absorber Set", "AP-SHK-1082", "Honda", "Shock Absorber",
      [ACTIVA], 980, 1320, 9,
      "Pair of rear shock absorbers for Honda Activa 6G."),
    P("Bajaj Pulsar 150 Rear Shock Absorber Set", "AP-SHK-1083", "Bajaj", "Shock Absorber",
      [PULSAR, AVENGER], 1050, 1420, 6,
      "Pair of rear shock absorbers for Bajaj Pulsar 150 and Avenger 220."),
    P("Royal Enfield Classic 350 Rear Shock Absorber Set", "AP-SHK-1084", "Royal Enfield", "Shock Absorber",
      [CLASSIC, BULLET, HUNTER, METEOR], 1950, 2600, 5,
      "Pair of rear shock absorbers for Royal Enfield Classic 350, Bullet 350, Hunter 350 and Meteor 350."),

    # ------------------------------------------------------------------ Horn
    P("Uno Minda 12V Horn (Universal Bike)", "AP-HRN-1085", "Uno Minda", "Horn",
      [SPLENDOR, ACTIVA, PULSAR, APACHE, FZ, CLASSIC, SHINE], 180, 270, 30,
      "Universal 12V bike horn, 105dB. Fits most motorcycles and scooters."),
    P("Bosch 12V Car Horn Set (High + Low)", "AP-HRN-1086", "Bosch", "Horn",
      [SWIFT, ALTO, BALENO, BREZZA], 520, 720, 10,
      "Bosch 12V car horn set (high + low tone) with relay."),

    # ------------------------------------------------------------------ Cable
    P("Hero Splendor Plus Clutch Cable", "AP-CBL-1087", "Hero", "Cable",
      [SPLENDOR, HF, PASSION, GLAMOUR], 65, 105, 40,
      "Genuine Hero clutch cable for Splendor Plus, HF Deluxe, Passion Pro and Glamour."),
    P("Hero Splendor Plus Accelerator Cable", "AP-CBL-1088", "Hero", "Cable",
      [SPLENDOR, HF, PASSION], 55, 90, 35,
      "Genuine Hero accelerator cable for Splendor Plus, HF Deluxe and Passion Pro."),
    P("Honda Activa 6G Brake Cable (Rear)", "AP-CBL-1089", "Honda", "Cable",
      [ACTIVA], 70, 110, 28,
      "Rear brake cable for Honda Activa 6G."),
    P("Bajaj Pulsar 150 Clutch Cable", "AP-CBL-1090", "Bajaj", "Cable",
      [PULSAR, AVENGER], 75, 115, 22,
      "Genuine Bajaj clutch cable for Pulsar 150 and Avenger 220."),
    P("TVS Apache RTR 160 Clutch Cable", "AP-CBL-1091", "TVS", "Cable",
      [APACHE], 80, 125, 14,
      "Genuine TVS clutch cable for Apache RTR 160."),
    P("Royal Enfield Classic 350 Clutch Cable", "AP-CBL-1092", "Royal Enfield", "Cable",
      [CLASSIC, BULLET, HUNTER], 120, 180, 18,
      "Genuine Royal Enfield clutch cable for Classic 350, Bullet 350 and Hunter 350."),

    # ------------------------------------------------------------------ Silencer
    P("Hero Splendor Plus Silencer / Exhaust Muffler", "AP-SLN-1093", "Hero", "Silencer",
      [SPLENDOR, HF, PASSION], 1650, 2190, 5,
      "OEM-type exhaust muffler for Hero Splendor Plus, HF Deluxe and Passion Pro."),
    P("Honda Activa 6G Exhaust Muffler", "AP-SLN-1094", "Honda", "Silencer",
      [ACTIVA], 1950, 2590, 4,
      "OEM-type exhaust muffler for Honda Activa 6G."),
    P("Bajaj Pulsar 150 Exhaust Muffler", "AP-SLN-1095", "Bajaj", "Silencer",
      [PULSAR], 2250, 2990, 0,
      "OEM-type exhaust muffler for Bajaj Pulsar 150. Currently out of stock."),
    P("Royal Enfield Classic 350 Exhaust Muffler (OEM Type)", "AP-SLN-1096", "Royal Enfield", "Silencer",
      [CLASSIC, BULLET], 3200, 4200, 4,
      "OEM-type exhaust muffler for Royal Enfield Classic 350 and Bullet 350."),

    # ------------------------------------------------------------------ Handle Grip
    P("Hero Splendor Plus Handle Grip Set", "AP-GRP-1097", "Hero", "Handle Grip",
      [SPLENDOR, HF, PASSION, GLAMOUR], 85, 135, 32,
      "Pair of handlebar grips for Hero Splendor Plus, HF Deluxe, Passion Pro and Glamour."),
    P("Honda Activa 6G Handle Grip Set", "AP-GRP-1098", "Honda", "Handle Grip",
      [ACTIVA, SHINE, SP125, UNICORN], 95, 150, 24,
      "Pair of handlebar grips for Honda Activa 6G, Shine 125, SP 125 and Unicorn 160."),
    P("Universal Anti-Slip Handle Grip Set (Bike)", "AP-GRP-1099", "OEM", "Handle Grip",
      [SPLENDOR, PULSAR, APACHE, FZ, GIXXER, CLASSIC, RAIDER], 110, 170, 26,
      "Universal anti-slip handlebar grip set for most motorcycles."),

    # ------------------------------------------------------------------ Seat Cover
    P("Hero Splendor Plus Seat Cover (Black)", "AP-SEA-1100", "Hero", "Seat Cover",
      [SPLENDOR, HF, PASSION], 230, 340, 12,
      "Black leatherette seat cover for Hero Splendor Plus, HF Deluxe and Passion Pro."),
    P("Honda Activa 6G Seat Cover (Black)", "AP-SEA-1101", "Honda", "Seat Cover",
      [ACTIVA], 260, 380, 10,
      "Black leatherette seat cover for Honda Activa 6G."),
    P("Royal Enfield Classic 350 Seat Cover (Brown)", "AP-SEA-1102", "Royal Enfield", "Seat Cover",
      [CLASSIC, BULLET, HUNTER], 420, 590, 6,
      "Brown vintage-style seat cover for Royal Enfield Classic 350, Bullet 350 and Hunter 350."),
    P("Universal Scooter Seat Cover (Activa / Jupiter / Access)", "AP-SEA-1103", "OEM", "Seat Cover",
      [ACTIVA, JUPITER, ACCESS, FASCINO, BURGMAN], 240, 350, 14,
      "Universal black seat cover for 110cc-125cc scooters."),

    # ------------------------------------------------------------------ Speedometer
    P("Hero Splendor Plus Speedometer Assembly", "AP-SPD-1104", "Hero", "Speedometer",
      [SPLENDOR, HF, PASSION], 620, 860, 6,
      "Speedometer assembly for Hero Splendor Plus, HF Deluxe and Passion Pro."),
    P("Honda Activa 6G Speedometer Assembly", "AP-SPD-1105", "Honda", "Speedometer",
      [ACTIVA], 890, 1210, 5,
      "Speedometer assembly for Honda Activa 6G."),
    P("Bajaj Pulsar 150 Speedometer Assembly", "AP-SPD-1106", "Bajaj", "Speedometer",
      [PULSAR], 950, 1290, 4,
      "Speedometer assembly for Bajaj Pulsar 150."),

    # ------------------------------------------------------------------ Piston Kit
    P("Hero Splendor Plus Piston Kit (Standard)", "AP-PST-1107", "Hero", "Piston Kit",
      [SPLENDOR, HF, PASSION], 520, 720, 9,
      "Standard bore piston kit with piston, rings, pin and circlips for Hero Splendor Plus, HF Deluxe and Passion Pro."),
    P("Honda Activa 6G Piston Kit (Standard)", "AP-PST-1108", "Honda", "Piston Kit",
      [ACTIVA], 560, 770, 7,
      "Standard bore piston kit for Honda Activa 6G."),
    P("Bajaj Pulsar 150 Piston Kit (Standard)", "AP-PST-1109", "Bajaj", "Piston Kit",
      [PULSAR], 640, 880, 6,
      "Standard bore piston kit for Bajaj Pulsar 150."),
    P("TVS Apache RTR 160 Piston Kit (Standard)", "AP-PST-1110", "TVS", "Piston Kit",
      [APACHE], 690, 940, 4,
      "Standard bore piston kit for TVS Apache RTR 160."),

    # ------------------------------------------------------------------ Mudguard
    P("Hero Splendor Plus Front Mudguard (Black)", "AP-MUD-1111", "Hero", "Mudguard",
      [SPLENDOR, HF], 380, 540, 8,
      "Front mudguard in black for Hero Splendor Plus and HF Deluxe."),
    P("Honda Activa 6G Front Mudguard (Grey)", "AP-MUD-1112", "Honda", "Mudguard",
      [ACTIVA], 420, 590, 6,
      "Front mudguard in grey for Honda Activa 6G."),
    P("TVS Jupiter 110 Front Mudguard (Black)", "AP-MUD-1113", "TVS", "Mudguard",
      [JUPITER], 390, 550, 5,
      "Front mudguard in black for TVS Jupiter 110."),

    # ------------------------------------------------------------------ Wiper Blade
    P("Maruti Suzuki Swift Wiper Blade Set (22\" + 16\")", "AP-WPR-1114", "Maruti Suzuki", "Wiper Blade",
      [SWIFT, BALENO, BREZZA], 380, 540, 12,
      "Wiper blade set (driver 22 inch + passenger 16 inch) for Maruti Suzuki Swift, Baleno and Brezza."),
    P("Maruti Suzuki Alto K10 Wiper Blade Set (20\" + 14\")", "AP-WPR-1115", "Maruti Suzuki", "Wiper Blade",
      [ALTO], 320, 460, 9,
      "Wiper blade set (driver 20 inch + passenger 14 inch) for Maruti Suzuki Alto K10."),
]

# Convenience counts for docs/tests
assert len({p["part_number"] for p in PRODUCTS}) == len(PRODUCTS), "Duplicate part numbers in demo data"
assert len({c["name"] for c in CATEGORIES}) == len(CATEGORIES), "Duplicate categories in demo data"
