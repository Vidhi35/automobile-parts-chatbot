"""Vocabulary used by the rule-based NLU (Hinglish + English).

Product / vehicle aliases are matched against the live database catalogue, so
admins can add new vehicles and categories at any time - their canonical names
always work, and the aliases below simply improve recognition for common
Hinglish spellings.
"""
from typing import Dict, List, Set

from ..seed_data import VEHICLES

# ---------------------------------------------------------------------------
# Vehicles: "Company|Model" -> extra aliases customers commonly type
# ---------------------------------------------------------------------------
VEHICLE_ALIASES: Dict[str, List[str]] = {
    f"{v['company']}|{v['model']}": list(v["aliases"]) for v in VEHICLES
}

# Company names / spellings -> canonical company (only applied when the
# canonical company actually exists in the database)
COMPANY_ALIASES: Dict[str, str] = {
    "hero": "Hero",
    "hero motocorp": "Hero",
    "hero honda": "Hero",
    "honda": "Honda",
    "bajaj": "Bajaj",
    "tvs": "TVS",
    "royal enfield": "Royal Enfield",
    "royal": "Royal Enfield",
    "enfield": "Royal Enfield",
    "yamaha": "Yamaha",
    "suzuki": "Suzuki",
    "maruti": "Maruti Suzuki",
    "maruti suzuki": "Maruti Suzuki",
}

# ---------------------------------------------------------------------------
# Categories: canonical category name -> extra aliases
# ---------------------------------------------------------------------------
CATEGORY_ALIASES: Dict[str, List[str]] = {
    "Engine Oil": ["engine oil", "oil", "mobil", "lubricant", "tel", "engine tel", "oil change"],
    "Oil Filter": ["oil filter", "oilfilter"],
    "Air Filter": ["air filter", "airfilter", "air cleaner"],
    "Brake Shoe": ["brake shoe", "brake shoes", "brakeshoe", "brake shoe set", "brake shoe kit"],
    "Brake Pad": ["brake pad", "brake pads", "disc pad", "disc brake pad", "brakepad"],
    "Clutch Plate": ["clutch plate", "clutch plates", "clutch kit", "clutch assembly", "clutch shoe", "clutch"],
    "Spark Plug": ["spark plug", "sparkplug", "plug"],
    "Chain Sprocket": ["chain sprocket", "chain kit", "chain set", "sprocket", "chain"],
    "Battery": ["battery", "batri", "bettery"],
    "Tyre": ["tyre", "tire", "tyres", "tires", "tube"],
    "Headlight": ["headlight", "head light", "headlamp", "head lamp", "headlight assembly", "head light assembly"],
    "Indicator": ["indicator", "indicators", "turn signal", "blinker"],
    "Rear View Mirror": ["rear view mirror", "side mirror", "mirror", "mirrors", "rvm"],
    "Shock Absorber": ["shock absorber", "shock absorbers", "shocker", "shockers", "suspension"],
    "Horn": ["horn", "horns"],
    "Cable": ["cable", "cables", "clutch cable", "brake cable", "accelerator cable", "acclerator cable"],
    "Silencer": ["silencer", "exhaust", "muffler", "silencer assembly", "exhaust muffler"],
    "Handle Grip": ["handle grip", "handle grips", "grip", "grips", "handle grip set"],
    "Seat Cover": ["seat cover", "seat covers", "seat"],
    "Speedometer": ["speedometer", "speedo", "meter", "speed meter", "odometer"],
    "Piston Kit": ["piston kit", "piston", "piston set", "piston rings"],
    "Mudguard": ["mudguard", "mud guard", "fender", "mudguard set"],
    "Wiper Blade": ["wiper blade", "wiper", "wiper blades", "wiper set"],
}

# ---------------------------------------------------------------------------
# Numbers written as words (Hinglish + English)
# ---------------------------------------------------------------------------
NUMBER_WORDS: Dict[str, int] = {
    "ek": 1, "ik": 1, "one": 1,
    "do": 2, "two": 2,
    "teen": 3, "tin": 3, "three": 3,
    "char": 4, "chaar": 4, "four": 4,
    "panch": 5, "paanch": 5, "panc": 5, "five": 5,
    "chhe": 6, "che": 6, "chah": 6, "chhah": 6, "six": 6,
    "saat": 7, "seven": 7,
    "aath": 8, "eight": 8,
    "nau": 9, "nine": 9,
    "das": 10, "dus": 10, "ten": 10,
    "gyarah": 11, "eleven": 11,
    "barah": 12, "twelve": 12,
    "pandrah": 15, "fifteen": 15,
    "bees": 20, "twenty": 20,
    "pachees": 25, "pachchis": 25, "twenty five": 25,
    "tees": 30, "thirty": 30,
    "pachaas": 50, "fifty": 50,
    "sau": 100, "hundred": 100,
}

# ---------------------------------------------------------------------------
# Filler words that carry no product information
# ---------------------------------------------------------------------------
STOPWORDS: Set[str] = {
    # Hindi/Hinglish particles & question words
    "ka", "ki", "ke", "ko", "se", "me", "mein", "mai", "hai", "hain", "hi", "ho", "hun", "hoon",
    "hu", "tha", "thi", "the", "kaa", "kii", "kya", "kyaa", "kyu", "kyun", "kaise", "kab",
    "kitne", "kitna", "kitni", "kaun", "kaunsa", "kaunsi", "konsa", "konsi", "kahan", "kaha",
    "chahiye", "chaiye", "chahie", "chaiyega", "chahiye", "chahta", "chahti", "chahte",
    "mujhe", "muje", "mujhko", "mere", "mera", "meri", "hum", "hume", "humein", "apna", "apne",
    "paas", "pass", "liye", "liye", "liya", "lena", "dena", "dijiye", "dijiye", "batao", "bata",
    "bataiye", "batayein", "batana", "please", "plz", "pls", "bhai", "bhaiya", "bhaiyya", "sir",
    "madam", "ji", "na", "to", "toh", "phir", "fir", "aur", "or", "ya", "ye", "yeh", "wo", "woh",
    "iska", "iski", "iske", "uska", "uski", "uske", "inka", "enka", "isme", "usme", "is", "it",
    "ka", "liye", "lagta", "lagega", "milega", "milegi", "milta", "milti", "mile", "sakte", "sakta",
    "sakti", "hoga", "hogi", "honge", "kar", "karna", "karo", "kardo", "kar", "krna", "kro",
    "karke", "karen", "karein", "kijiye", "krdo", "karde", "karwa", "karwana", "chalu", "chalega",
    "price", "rate", "cost", "kitne", "rupees", "rupaye", "rs", "inr", "only", "ka", "batao",
    "available", "availability", "stock", "hai", "kya", "h", "ok", "okay", "haan", "ha", "yes",
    "no", "nahi", "nhi", "ji", "sirf", "only", "ek", "ek", "baat", "bar", "baar", "wala", "wali",
    "wale", "vala", "vali", "vale", "number", "no", "details", "detail", "info", "information",
    "jankari", "janana", "jaanna", "hai", "chahiye", "problem", "dikkat", "issue", "please",
    # English fillers
    "the", "a", "an", "of", "for", "to", "in", "on", "at", "is", "are", "am", "was", "were",
    "i", "me", "my", "mine", "we", "our", "you", "your", "he", "she", "they", "it", "its",
    "need", "want", "wants", "wanted", "have", "has", "had", "do", "does", "did", "can", "could",
    "would", "will", "shall", "should", "may", "might", "must", "please", "kindly", "sir", "madam",
    "what", "which", "how", "much", "many", "price", "prices", "rate", "cost", "available",
    "availability", "stock", "please", "tell", "show", "give", "find", "search", "looking",
    "look", "there", "here", "this", "that", "these", "those", "and", "or", "but", "with",
    "from", "about", "any", "some", "there", "whats", "what's", "s", "me", "plz", "pls",
    # order flow words
    "order", "orders", "place", "placing", "book", "booking", "buy", "purchase", "want", "lena",
    "le", "lun", "lu", "chahiye", "karna", "karwana", "dena", "hai", "now", "abhi", "jaldi",
    # quantity units
    "piece", "pieces", "pcs", "pc", "nos", "unit", "units", "set", "sets", "kit", "kits",
    "nag", "adad", "qty", "quantity",
    # generic words that do not describe a specific part
    "part", "parts", "spare", "spares", "product", "products", "item", "items", "cheez",
    "cheeze", "cheezon", "saman", "saamaan", "kuch", "bhi", "koi", "konsa", "kaunsa",
    "dikhao", "dikha", "dikhaiye", "dikhayein", "options", "option", "list", "suggest",
    "suggestion", "suggestions", "recommend", "best", "achha", "accha", "bataao", "chahiye",
}

# ---------------------------------------------------------------------------
# Intent keywords
# ---------------------------------------------------------------------------
GREETING_WORDS: Set[str] = {
    "hi", "hii", "hiii", "hello", "helo", "hey", "heyy", "namaste", "namaskar", "salam",
    "namasthe", "yo", "hola", "good morning", "good afternoon", "good evening", "good day",
    "ram ram", "jai", "jay", "shri", "start",
}

THANKS_WORDS: Set[str] = {
    "thanks", "thank", "thankyou", "thank you", "thx", "dhanyavad", "dhanyavaad",
    "dhanyawad", "shukriya", "shukria", "great", "nice", "awesome", "badhiya", "bahut badhiya",
}

HELP_PHRASES: List[str] = [
    "help", "madad", "what can you do", "kya kar sakte", "kaise use", "how to use", "how to order",
    "kaise order", "order kaise", "guide", "instructions", "kya kya", "sahayata",
]

CANCEL_PHRASES: List[str] = [
    "cancel", "reset", "restart", "start over", "new chat", "clear chat", "chhodo", "chhod do",
    "chhod", "radd", "bhool jao", "bhul jao", "shuru se", "pehle se", "cancel order", "cancel karo",
    "cancel kardo", "cancel kar do", "rehne do", "ruko", "stop", "naya search", "new search",
    "naya product", "kuch aur chahiye", "kuch aur", "kuch naya",
]

TRACK_KEYWORDS: List[str] = [
    "track", "tracking", "kahan", "kaha", "kahan tak", "kaha tak", "pahunch", "pahuche",
    "pahuncha", "pahunchi", "status", "order id", "mera order", "my order", "delivery status",
    "shipment", "dispatched", "dispatch", "order kahan", "order kaha",
]

ORDER_WORDS: Set[str] = {"order", "book", "buy", "purchase", "khareed", "khareedna", "kharid",
                         "kharidna", "khareedo", "mangwana", "mangao"}

# ---------------------------------------------------------------------------
# Yes / No answers
# ---------------------------------------------------------------------------
YES_WORDS: Set[str] = {
    "yes", "y", "yeah", "yep", "yup", "haan", "han", "ha", "haa", "haanji", "ji", "ok", "okay",
    "okey", "confirm", "confirmed", "sure", "proceed", "bilkul", "theek", "thik", "sahi", "hoga",
    "hogi", "done", "kardo", "kro", "aage", "continue", "right",
}

NO_WORDS: Set[str] = {
    "no", "n", "nope", "nahi", "nahin", "nai", "na", "nhi", "mat", "ruko", "band", "bandh",
    "cancel", "cancelled", "canceled", "abhi nahi", "nahi chahiye", "nhi chahiye", "not now",
    "later", "baad me", "baad mein",
}

# Words that indicate a delivery preference
PICKUP_WORDS: List[str] = [
    "pickup", "pick up", "pick-up", "shop", "dukan", "dukaan", "store", "self", "aaunga",
    "aa jaunga", "collect", "myself", "khud", "udhar", "wahan", "wahin", "aakar", "aake",
]
DELIVERY_WORDS: List[str] = [
    "delivery", "deliver", "home", "ghar", "address", "courier", "bhej", "send", "bhejo",
    "doorstep", "pahuncha do", "pahucha do",
]
