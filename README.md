# Duplicate Listing Finder

Groups marketplace listings of the same product, even when sellers write titles differently
(typos, extra words, different word order, different casing).

## How to run

```
python main.py
```

Python 3, standard library only. If `listings.csv` is missing, the script generates 500 fake listings
(`id,title,price,true_product`) from 61 real-looking products. To use your own data, put a
`listings.csv` with `id,title,price` in the same folder. The precision/recall self-check is
skipped when there is no `true_product` column.

## How the matching works

1. **Clean** the title: lowercase, remove punctuation, drop filler words ("brand new", "sealed"), and join "256 gb" into "256gb".
2. **Extract attributes** with regex: storage, model number (13, s23, m2, 1000xm4), keywords (pro / max / plus / mini / ultra) and color.
3. **Blocking**: only listings of the same brand are compared (brand is found from words like apple / iphone / galaxy).
4. **Match rule**: two listings are the same product only if all attributes are identical AND the title similarity
   (`difflib.SequenceMatcher` on the sorted words, so word order doesn't matter) is at least 0.8.
5. **Group** matches with union-find. Group confidence = average pair similarity inside the group.

Attributes are checked first, so look-alikes (iPhone 13 vs 13 Pro, 128GB vs 256GB, black vs blue) never merge,
even though their titles are very similar.

## Sample output (generated data)

```
Total listings: 500
Distinct products found: 61
Groups with more than one listing: 61
Overall confidence: 0.948
Precision: 1.000  Recall: 1.000
```

The generated data is fairly clean, so the perfect score will be lower on messy real data.

## Known limitations

- Brand words and colors are not typo-corrected; a misspelled brand ("Samsnug") lands in the "other" block and may be missed.
- If a seller leaves out the storage or color, the listing will not match the ones that include it (strict rule, chosen to avoid wrong merges).
- Attribute rules are hand-written for electronics; other categories (clothes, books) need their own rules.
- Same storage written in different units (1TB vs 1024GB) is treated as different.
- Pairwise comparison inside a brand block is O(n^2); fine for 500 listings, not for millions.

## Design note: 20 million listings, 100,000 new per day

- **Block, never compare all pairs.** Split by category + brand (+ model number) so each block is small. Comparing 20M x 20M is impossible; comparing within blocks of a few hundred is cheap.
- **Cheap exact keys first.** Precompute a normalized key (brand + model + storage + keywords + color) per listing. Same key means same group immediately, with no fuzzy comparison. Fuzzy matching is only for leftovers.
- **Incremental matching.** A new listing is matched only against existing group representatives in its block, not the whole catalog. It joins a group, or starts a new one. 100k/day is a small daily job.
- **Better candidate generation at scale.** Use MinHash/LSH on title tokens, or text embeddings with an approximate nearest-neighbour index, to find candidates when blocking keys are missing or noisy. The attribute-conflict check still runs on every candidate pair.
- **Store group IDs, run in batches.** Keep `listing_id -> group_id` in a database, process new listings in a nightly batch or a stream (Kafka-style queue). Re-cluster only the groups touched by new listings.
- **Humans and monitoring.** Send low-confidence matches (score near the threshold) to a review queue, and audit a random sample of groups each week to track precision. Because a wrong merge is as bad as a miss, keep the threshold strict and tune it with those audits.
