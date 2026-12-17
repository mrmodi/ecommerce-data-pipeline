"""Generate intentionally corrupted synthetic source datasets from verified baselines."""
import csv
import hashlib
import json
import random
import shutil
from pathlib import Path
import ijson

ROOT = Path(__file__).resolve().parents[2] / 'data'
FILES = {'customers.csv': (500000, 'customer_id'), 'products.json': (100000, 'product_id'), 'orders.json': (2000000, 'order_id'), 'order_items.csv': (5000000, 'item_id'), 'payments.jsonl': (2400000, 'payment_id')}
RULES = {
 'customers.csv': [('name', ''), ('email', 'invalid-email'), ('phone', '123'), ('status', 'unknown'), ('registration_date', 'invalid-date'), ('customer_id', '1')],
 'products.json': [('sku', ''), ('selling_price', -10), ('stock_quantity', -5), ('tax_rate', 150), ('product_id', 1), ('selling_price', 'unknown')],
 'orders.json': [('customer_id', 999999999), ('order_status', 'Unknown'), ('total_amount', -1), ('order_date', 'invalid-date'), ('currency', 'USD'), ('shipping_pincode', 'ABC')],
 'order_items.csv': [('product_id', '999999999'), ('order_id', '999999999'), ('quantity', '0'), ('unit_price', 'abc'), ('total_amount', '-1'), ('item_id', '1')],
 'payments.jsonl': [('order_id', 999999999), ('payment_amount', -1), ('payment_status', 'Unknown'), ('transaction_id', 'TXN-0000000001'), ('currency', 'USD'), ('payment_date', 'invalid-date'), ('__malformed__', None)]}

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()

def dump(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(',', ':'))

def records(path):
    with path.open('r', encoding='utf-8-sig', newline='') as f:
        if path.suffix == '.csv':
            yield from csv.DictReader(f)
        elif path.suffix == '.json':
            yield from ijson.items(f, 'item', use_float=True)
        else:
            for line in f:
                yield json.loads(line)

def transform(src, dst, expected, key, manifest, rng):
    rules = RULES[src.name]
    count = 0
    with dst.open('w', encoding='utf-8', newline='') as out:
        writer = None
        if src.suffix == '.json': out.write('[')
        for count, row in enumerate(records(src), 1):
            if key not in row: raise ValueError('Missing baseline identifier')
            if count == 1:
                rules = [(k,v) for k,v in rules if k in row or k == '__malformed__']
                if not rules: raise ValueError('No applicable rules')
                if src.suffix == '.csv':
                    writer = csv.DictWriter(out, fieldnames=list(row))
                    writer.writeheader()
            malformed = False
            if count > 1 and rng.random() < .012:
                field, value = rng.choice(rules)
                old = row.get(field)
                if field == '__malformed__':
                    malformed = True
                    event = {'file':src.name,'row':count,'id':row[key],'field':field,'before':row,'after':dump(row)[:-1]}
                else:
                    event = {'file':src.name,'row':count,'id':row[key],'field':field,'before':old,'after':value}
                    row[field] = value
                if malformed or old != value:
                    manifest.write(dump(event)+'\n')
            if writer is not None: writer.writerow(row)
            elif src.suffix == '.json':
                if count > 1: out.write(',')
                out.write(dump(row))
            else: out.write((dump(row)[:-1] if malformed else dump(row))+'\n')
            if count % 100000 == 0: print(f'{src.name}: {count:,} source records processed', flush=True)
        if src.suffix == '.json': out.write(']')
    if count != expected: raise ValueError('Unexpected source record count')

def main():
    baseline, raw, manifests = (ROOT / p for p in ('baseline','raw','quality_manifest'))
    work = ROOT / 'injection_work'
    final = manifests / 'injected_issues.jsonl'
    metadata = manifests / 'injection_run.json'
    if work.exists() or final.exists() or metadata.exists():
        raise RuntimeError('Existing injection or recovery state; stop and review before retrying')
    hashes = {name:digest(baseline/name) for name in FILES}
    if any(digest(raw/name) != h for name,h in hashes.items()):
        raise RuntimeError('Raw files do not match baseline; refusing to overwrite')
    if shutil.disk_usage(ROOT).free < 2 * sum((baseline/n).stat().st_size for n in FILES):
        raise RuntimeError('Insufficient free disk space')
    work.mkdir()
    new = work/'new'; new.mkdir()
    old = work/'old'; old.mkdir()
    rng = random.Random(82741)
    try:
        with (work/'issues.jsonl').open('w', encoding='utf-8') as manifest:
            for name,(count,key) in FILES.items():
                transform(baseline/name,new/name,count,key,manifest,rng)
        if any(digest(baseline/n) != h or digest(raw/n) != h for n,h in hashes.items()):
            raise RuntimeError('Source changed during processing')
        output_hashes = {n:digest(new/n) for n in FILES}
        if any(output_hashes[n] == hashes[n] for n in FILES):
            raise RuntimeError('An output is unchanged')
        (work/'run.json').write_text(dump({'baseline_sha256':hashes,'raw_sha256':output_hashes,'source_counts':{n:v[0] for n,v in FILES.items()}}), encoding='utf-8')
        for n in FILES:
            (raw/n).replace(old/n)
            (new/n).replace(raw/n)
        (work/'issues.jsonl').replace(final)
        (work/'run.json').replace(metadata)
        if any(digest(raw/n) != output_hashes[n] or digest(baseline/n) != hashes[n] for n in FILES):
            raise RuntimeError('Final integrity check failed')
    except BaseException:
        for n in FILES:
            if (old/n).exists(): (old/n).replace(raw/n)
        final.unlink(missing_ok=True)
        metadata.unlink(missing_ok=True)
        shutil.rmtree(work)
        raise
    shutil.rmtree(work)
    print('FINAL RESULT: INJECTION COMPLETED; BASELINE INTEGRITY PASSED')

if __name__ == '__main__':
    main()
