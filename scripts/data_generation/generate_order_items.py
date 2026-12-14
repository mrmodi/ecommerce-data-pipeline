"""Exercise 32: stream baseline orders into deterministic order items."""
import csv
import time
from datetime import datetime
from decimal import Decimal
import ijson
import generate_orders as g
from order_item_utils import generate_order_items, get_item_count

OUTPUT = g.DATA_DIR / 'order_items.csv'
TEMP = OUTPUT.with_suffix('.csv.tmp')
FIELDS = ['item_id','order_id','product_id','quantity','unit_price','subtotal','discount_amount','tax_rate','tax_amount','total_amount','created_at','updated_at']

def money(paise):
    return f'{Decimal(paise)/100:.2f}'

def main():
    start = time.perf_counter()
    products = g.load_products()
    dates = g.prepare_product_selection(products)
    count = orders = 0
    try:
        with g.OUTPUT_FILE.open('rb') as source, TEMP.open('w', encoding='utf-8', newline='') as target:
            writer = csv.DictWriter(target, fieldnames=FIELDS)
            writer.writeheader()
            for order in ijson.items(source, 'item'):
                orders += 1
                oid = order['order_id']
                g.require(oid == orders, 'Unexpected parent order sequence')
                date = datetime.strptime(order['order_date'], '%Y-%m-%d %H:%M:%S')
                items = generate_order_items(oid, date, products, dates)
                g.require(len(items) == get_item_count(oid), f'Item count mismatch: {oid}')
                for field in ('subtotal','discount_amount','tax_amount'):
                    g.require(sum(i[field+'_paise'] for i in items) == Decimal(order[field])*100, f'{field} mismatch: {oid}')
                g.require(sum(i['total_amount_paise'] for i in items) + Decimal(order['shipping_charge'])*100 == Decimal(order['total_amount'])*100, f'Total mismatch: {oid}')
                for item in items:
                    count += 1
                    writer.writerow(dict(item_id=count, order_id=oid, product_id=item['product_id'], quantity=item['quantity'], unit_price=money(item['unit_price_paise']), subtotal=money(item['subtotal_paise']), discount_amount=money(item['discount_amount_paise']), tax_rate=money(item['tax_rate_basis_points']), tax_amount=money(item['tax_amount_paise']), total_amount=money(item['total_amount_paise']), created_at=order['order_date'], updated_at=order['order_date']))
                if orders % 100_000 == 0:
                    print(f'{orders:,} orders | {count:,} items | {count/(time.perf_counter()-start):,.0f} items/s')
        g.require(orders == g.TOTAL_ORDERS and count == g.TOTAL_ORDER_ITEMS, 'Final count mismatch')
        TEMP.replace(OUTPUT)
    except (Exception, KeyboardInterrupt):
        TEMP.unlink(missing_ok=True)
        raise
    elapsed = time.perf_counter()-start
    print(f'Orders: {orders:,}\nItems: {count:,}\nFile size: {OUTPUT.stat().st_size/1024**2:.2f} MiB\nElapsed: {elapsed:.2f}s\nThroughput: {count/elapsed:,.2f} items/s\nOutput: {OUTPUT}\nFINAL RESULT: GENERATION PASSED')

if __name__ == '__main__':
    main()
