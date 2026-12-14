"""Independent streaming verification of the sorted baseline item CSV."""
import csv
import json
import time
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from collections import Counter
from pathlib import Path
import ijson

DATA = Path(__file__).resolve().parents[2] / 'data' / 'raw'
FIELDS = ['item_id','order_id','product_id','quantity','unit_price','subtotal','discount_amount','tax_rate','tax_amount','total_amount','created_at','updated_at']
CENT = Decimal('0.01')
EXPECTED = Counter({1:600000,2:500000,3:400000,4:300000,5:200000})

def require(condition, message):
    if not condition:
        raise ValueError(message)

def amount(row, field):
    value = Decimal(row[field])
    require(value.is_finite() and 0 <= value < Decimal('10000000000') and value == value.quantize(CENT), f'Invalid {field}')
    return value

def main():
    start = time.perf_counter()
    with (DATA/'products.json').open(encoding='utf-8') as f:
        products = {p['product_id']:(datetime.fromisoformat(p['created_at']), Decimal(str(p['tax_rate']))) for p in json.load(f, parse_float=Decimal)}
    require(len(products)==100000, 'Product count mismatch')
    count = orders = 0
    distribution = Counter()
    totals = [Decimal(0)]*4
    with (DATA/'orders.json').open('rb') as source, (DATA/'order_items.csv').open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f)
        require(reader.fieldnames == FIELDS, 'CSV header mismatch')
        row = next(reader, None)
        for order in ijson.items(source,'item'):
            orders += 1
            oid = order['order_id']
            require(oid == orders, 'Parent order sequence mismatch')
            sums = [Decimal(0)]*4
            n = 0
            while row is not None and int(row['order_id']) == oid:
                count += 1
                n += 1
                require(set(row)==set(FIELDS) and all(row[k] not in (None,'') for k in FIELDS), f'Invalid row {count}')
                require(int(row['item_id'])==count, f'Item ID sequence mismatch at {count}')
                pid = int(row['product_id'])
                require(pid in products, f'Unknown product at {count}')
                created = datetime.fromisoformat(row['created_at'])
                updated = datetime.fromisoformat(row['updated_at'])
                date = datetime.fromisoformat(order['order_date'])
                require(products[pid][0] <= date == created == updated, f'Timestamp mismatch at {count}')
                q = int(row['quantity'])
                price, subtotal, discount, tax_rate, tax, total = [amount(row,k) for k in ('unit_price','subtotal','discount_amount','tax_rate','tax_amount','total_amount')]
                require(1<=q<=5 and price>0 and subtotal==q*price and discount<=subtotal, f'Item arithmetic mismatch at {count}')
                require(0<=tax_rate<=100 and tax_rate==products[pid][1], f'Tax rate mismatch at {count}')
                require(tax==((subtotal-discount)*tax_rate/100).quantize(CENT,rounding=ROUND_HALF_UP), f'Tax mismatch at {count}')
                require(total==subtotal-discount+tax, f'Total mismatch at {count}')
                for i,v in enumerate((subtotal,discount,tax,total)):
                    sums[i]+=v
                row = next(reader,None)
            require(1<=n<=5, f'Invalid item count for order {oid}')
            distribution[n]+=1
            require(sums[:3]==[Decimal(order[k]) for k in ('subtotal','discount_amount','tax_amount')], f'Parent amounts mismatch: {oid}')
            require(sums[3]+Decimal(order['shipping_charge'])==Decimal(order['total_amount']), f'Parent total mismatch: {oid}')
            for i,v in enumerate(sums):
                totals[i]+=v
            if orders%100000==0:
                print(f'{orders:,} orders | {count:,} verified items')
        require(row is None,'Unexpected extra item rows')
    require(orders==2000000 and count==5000000,'Final count mismatch')
    require(distribution==EXPECTED,'Item distribution mismatch')
    elapsed=time.perf_counter()-start
    print(f'Orders: {orders:,}\nItems: {count:,}\nDistribution: {dict(sorted(distribution.items()))}')
    for key,value in zip(('Subtotal','Discount','Tax','Item total excluding shipping'),totals):
        print(f'{key}: INR {value:,.2f}')
    print(f'Elapsed: {elapsed:.2f}s\nThroughput: {count/elapsed:,.2f} items/s\nFINAL RESULT: ALL VERIFICATION CHECKS PASSED')

if __name__=='__main__':
    main()
