# Duplicate Listing Finder - groups marketplace listings of the same product.
# Run: python main.py   (standard library only)
import csv, os, random, re
from collections import Counter, defaultdict
from difflib import SequenceMatcher

FILE = "listings.csv"
THRESHOLD = 0.8  # min title similarity to call two listings the same product

# words that point to a brand (used to only compare listings inside the same brand)
BRANDS = {"apple": "apple", "iphone": "apple", "macbook": "apple", "airpods": "apple",
          "samsung": "samsung", "galaxy": "samsung", "google": "google", "pixel": "google",
          "oneplus": "oneplus", "dell": "dell", "xps": "dell", "hp": "hp", "pavilion": "hp",
          "lenovo": "lenovo", "thinkpad": "lenovo", "sony": "sony", "bose": "bose", "jbl": "jbl"}
COLORS = {"black", "white", "blue", "green", "silver", "graphite", "purple", "gold", "cream", "midnight", "gray"}
KEYWORDS = ["pro", "max", "plus", "mini", "ultra"]
FILLER = {"brand", "new", "free", "shipping", "sealed", "unlocked", "original", "fast", "delivery",
          "warranty", "genuine", "official", "box", "sale", "hot", "deal", "offer", "latest",
          "wireless", "headphones", "smartphone", "phone", "laptop", "the", "with", "in", "for"}

# name, storages, colors, base price  -> every storage/color combo is its own product
FAMILIES = [
    ("Apple iPhone 13", ["128GB", "256GB"], ["Blue", "Black"], 600),
    ("Apple iPhone 13 Pro", ["128GB", "256GB"], ["Graphite", "Silver"], 800),
    ("Apple iPhone 14", ["128GB", "256GB"], ["Blue", "Purple"], 700),
    ("Apple iPhone 14 Pro Max", ["256GB", "512GB"], ["Black", "Gold"], 1100),
    ("Samsung Galaxy S23", ["128GB", "256GB"], ["Black", "Green"], 750),
    ("Samsung Galaxy S23 Plus", ["256GB", "512GB"], ["Black", "Cream"], 900),
    ("Samsung Galaxy S23 Ultra", ["256GB", "512GB"], ["Black", "Green"], 1100),
    ("Google Pixel 7", ["128GB", "256GB"], ["Black", "White"], 500),
    ("Google Pixel 7 Pro", ["128GB", "256GB"], ["Black", "White"], 650),
    ("OnePlus 11", ["128GB", "256GB"], ["Black", "Green"], 600),
    ("Apple MacBook Air M2", ["256GB", "512GB"], ["Silver", "Midnight"], 1100),
    ("Dell XPS 13", ["512GB", "1TB"], ["Silver"], 1200),
    ("HP Pavilion 15", ["512GB", "1TB"], ["Silver"], 700),
    ("Lenovo ThinkPad X1 Carbon", ["512GB", "1TB"], ["Black"], 1500),
    ("Sony WH-1000XM4", [""], ["Black", "Silver"], 250),
    ("Sony WH-1000XM5", [""], ["Black", "Silver"], 350),
    ("Bose QuietComfort 45", [""], ["Black", "White"], 300),
    ("Apple AirPods Pro", [""], ["White"], 220),
    ("Apple AirPods Max", [""], ["Silver", "Gray"], 500),
    ("JBL Flip 6", [""], ["Blue", "Black"], 120),
]
EXTRAS = ["brand new", "free shipping", "sealed", "unlocked", "original", "fast delivery", "warranty", "best deal"]


def typo(word):
    # swap two neighbouring letters in long plain words (never brands or colors)
    if len(word) > 5 and word.isalpha() and word.lower() not in BRANDS and word.lower() not in COLORS and random.random() < 0.2:
        i = random.randint(0, len(word) - 2)
        return word[:i] + word[i + 1] + word[i] + word[i + 2:]
    return word


def messy_title(name, storage, color):
    words = name.split()
    # sometimes sellers skip the brand ("iPhone 13" instead of "Apple iPhone 13")
    if len(words) > 1 and words[0].lower() in BRANDS and words[1].lower() in BRANDS and random.random() < 0.3:
        words = words[1:]
    words = [typo(w) for w in words] + [w for w in (storage, color) if w]
    words += random.choice(EXTRAS).split() if random.random() < 0.6 else []
    shuffled = random.random() < 0.4
    if shuffled:
        random.shuffle(words)
    title = " ".join(words)
    if storage and not shuffled and random.random() < 0.3:
        title = title.replace(storage, storage[:-2] + " " + storage[-2:])  # "256 GB"
    return random.choice([title, title.lower(), title.upper()])


def make_listings():
    random.seed(42)
    products = [(n, s, c, p + 100 * ss.index(s)) for n, ss, cs, p in FAMILIES for s in ss for c in cs]
    rows = []
    for i in range(500):
        pid = i % len(products)
        name, s, c, price = products[pid]
        rows.append([messy_title(name, s, c), round(price * random.uniform(0.9, 1.1), 2), pid])
    random.shuffle(rows)
    with open(FILE, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "title", "price", "true_product"])
        for n, r in enumerate(rows, 1):
            w.writerow([n] + r)


def clean(title):
    t = re.sub(r"[^a-z0-9 ]", " ", title.lower())
    t = re.sub(r"(\d+)\s+(gb|tb)\b", r"\1\2", t)  # "256 gb" -> "256gb"
    return [w for w in t.split() if w not in FILLER]


def get_attributes(words):
    storage, model = "", []
    for w in words:
        if re.fullmatch(r"\d+(gb|tb)", w):
            storage = w
        elif any(ch.isdigit() for ch in w):
            model.append(w)  # things like 13, s23, m2, 1000xm4
    keys = tuple(k for k in KEYWORDS if k in words)
    colors = tuple(sorted(c for c in words if c in COLORS))
    return (storage, tuple(sorted(model)), keys, colors)


def find(parent, x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


def similarity(a, b):
    # compare sorted words so word order doesn't matter
    return SequenceMatcher(None, a["text"], b["text"]).ratio()


def main():
    if not os.path.exists(FILE):
        make_listings()
    listings = list(csv.DictReader(open(FILE)))
    for l in listings:
        words = clean(l["title"])
        l["text"] = " ".join(sorted(words))
        l["attrs"] = get_attributes(words)
        l["brand"] = next((BRANDS[w] for w in words if w in BRANDS), "other")

    # only compare listings of the same brand
    blocks = defaultdict(list)
    for i, l in enumerate(listings):
        blocks[l["brand"]].append(i)

    parent = list(range(len(listings)))
    for ids in blocks.values():
        for x in range(len(ids)):
            for y in range(x + 1, len(ids)):
                a, b = listings[ids[x]], listings[ids[y]]
                if a["attrs"] != b["attrs"]:
                    continue  # storage / model / pro-max-plus-mini / color differ -> different product
                if similarity(a, b) >= THRESHOLD:
                    parent[find(parent, ids[x])] = find(parent, ids[y])

    groups = defaultdict(list)
    for i in range(len(listings)):
        groups[find(parent, i)].append(i)
    multi = [g for g in groups.values() if len(g) > 1]

    # confidence of a group = average similarity of all pairs inside it
    confs = []
    for g in multi:
        sims = [similarity(listings[g[x]], listings[g[y]]) for x in range(len(g)) for y in range(x + 1, len(g))]
        confs.append(sum(sims) / len(sims))

    print("Total listings:", len(listings))
    print("Distinct products found:", len(groups))
    print("Groups with more than one listing:", len(multi))
    print("Overall confidence: %.3f" % (sum(confs) / len(confs)))
    for g in multi[:3]:
        print("\nSample group (%d listings):" % len(g))
        for i in g[:5]:
            print("  -", listings[i]["title"])

    # self-check against the generator's labels (only if the column exists)
    if "true_product" in listings[0]:
        pairs = lambda n: n * (n - 1) // 2
        truth = [l["true_product"] for l in listings]
        label = [find(parent, i) for i in range(len(listings))]
        right = sum(pairs(c) for c in Counter(zip(label, truth)).values())
        precision = right / sum(pairs(c) for c in Counter(label).values())
        recall = right / sum(pairs(c) for c in Counter(truth).values())
        print("\nPrecision: %.3f  Recall: %.3f" % (precision, recall))


main()
