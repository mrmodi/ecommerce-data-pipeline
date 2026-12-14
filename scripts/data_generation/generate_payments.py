import json
import random
import time
from collections import Counter
from decimal import Decimal
from pathlib import Path
import ijson

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'data' / 'raw'
ORDERS = DATA / 'orders.json'
OUTPUT = DATA / 'payments.jsonl'
TEMP = DATA / 'payments.jsonl.tmp'
METHODS = ['UPI', 'Credit Card', 'Debit Card', 'Net Banking', 'Wallet']
GATEWAYS = ['Razorpay', 'PayU', 'Cashfree', 'Stripe']

def main():
    rng = random.Random(42)
    start = time.perf_counter()
    counts = Counter()
    order_count = payment_id = retries = cancelled_refunds = 0
    totals = Counter()
    try:
        with ORDERS.open('rb') as source, TEMP.open('w', encoding='utf-8', newline='\n') as out:
            for order in ijson.items(source, 'item'):
                order_count += 1
                if order['order_id'] != order_count:
                    raise ValueError('Unexpected order ID sequence')
                status = order['order_status']
                amount = Decimal(order['total_amount'])
                if amount <= 0 or amount != amount.quantize(Decimal('.01')):
                    raise ValueError('Invalid order amount')
                method = rng.choice(METHODS)
                gateway = rng.choice(GATEWAYS)
                date = order['order_date']
                retry = status == 'Delivered' and retries < 220000
                refund = status == 'Returned' or (status == 'Cancelled' and cancelled_refunds < 80000)
                if status == 'Cancelled' and refund:
                    cancelled_refunds += 1
                if status in ('Delivered', 'Shipped', 'Processing', 'Confirmed') and not retry and rng.random() < .15:
                    method, gateway = 'COD', 'Internal'
                def emit(state, kind='Payment', original=None, reason=None, timestamp=date):
                    nonlocal payment_id
                    payment_id += 1
                    row = dict(payment_id=payment_id, order_id=order_count,
                               transaction_id=f'TXN-{payment_id:010d}', payment_amount=float(amount),
                               currency='INR', payment_method=method, payment_status=state,
                               transaction_type=kind, payment_gateway=gateway, payment_date=timestamp,
                               failure_reason=reason, original_payment_id=original,
                               created_at=timestamp, updated_at=timestamp)
                    out.write(json.dumps(row, separators=(',', ':'), allow_nan=False) + '\n')
                    counts[(kind, state)] += 1
                    if state == 'Success':
                        totals[kind] += amount
                    return payment_id
                if retry:
                    emit('Failed', reason=rng.choice(['Insufficient funds', 'Gateway timeout', 'Bank declined']))
                    retries += 1
                if refund or status == 'Delivered' or (status in ('Confirmed','Processing','Shipped') and method != 'COD'):
                    original = emit('Success', timestamp=order['delivered_at'] if method == 'COD' else (order['updated_at'] if retry else date))
                    if refund:
                        emit('Success', 'Refund', original, timestamp=order['updated_at'])
                elif status == 'Cancelled':
                    emit('Cancelled', timestamp=order['updated_at'])
                elif status in ('Pending','Confirmed','Processing','Shipped'):
                    emit('Pending')
                else:
                    raise ValueError(f'Unknown status {status}')
                if order_count % 100000 == 0:
                    print(f'{order_count:,} orders | {payment_id:,} transactions')
        if (order_count, payment_id, retries, cancelled_refunds, counts['Refund','Success']) != (2000000,2400000,220000,80000,180000):
            raise ValueError('Unexpected final counts')
        TEMP.replace(OUTPUT)
    except (Exception, KeyboardInterrupt):
        TEMP.unlink(missing_ok=True)
        raise
    elapsed = time.perf_counter()-start
    print('Orders:', f'{order_count:,}', '| Transactions:', f'{payment_id:,}')
    print('Distribution:', dict(counts))
    print(f'Successful payments: INR {totals["Payment"]:,.2f}')
    print(f'Successful refunds: INR {totals["Refund"]:,.2f}')
    print(f'Net collected: INR {totals["Payment"]-totals["Refund"]:,.2f}')
    print(f'File size: {OUTPUT.stat().st_size/1048576:,.2f} MiB | Elapsed: {elapsed:.2f}s | Throughput: {payment_id/elapsed:,.2f}/s')
    print('FINAL RESULT: GENERATION PASSED')

if __name__ == '__main__':
    main()
