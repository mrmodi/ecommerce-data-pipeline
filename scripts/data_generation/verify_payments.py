import json
import time
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path
import ijson

DATA = Path(__file__).resolve().parents[2] / 'data' / 'raw'
FIELDS = set('payment_id order_id transaction_id payment_amount currency payment_method payment_status transaction_type payment_gateway payment_date failure_reason original_payment_id created_at updated_at'.split())

def require(condition, message):
    if not condition:
        raise ValueError(message)

def main():
    start = time.perf_counter()
    counts, totals, refunds = Counter(), Counter(), Counter()
    order_count = payment_count = 0
    with (DATA/'orders.json').open('rb') as orders, (DATA/'payments.jsonl').open(encoding='utf-8') as payments:
        def next_row():
            line = payments.readline()
            return json.loads(line, parse_float=Decimal) if line else None
        row = next_row()
        for order in ijson.items(orders, 'item'):
            order_count += 1
            oid = order['order_id']
            require(oid == order_count, 'Order sequence mismatch')
            amount = Decimal(order['total_amount'])
            group = []
            while row is not None and row['order_id'] == oid:
                payment_count += 1
                require(set(row) == FIELDS, f'Schema mismatch at {payment_count}')
                require(type(row['payment_id']) is int and row['payment_id'] == payment_count, 'Payment ID mismatch')
                require(type(row['order_id']) is int, 'Order ID type mismatch')
                require(row['transaction_id'] == f'TXN-{payment_count:010d}', 'Transaction ID mismatch')
                require(type(row['payment_amount']) in (int, Decimal), 'Invalid amount type')
                value = Decimal(row['payment_amount'])
                require(value.is_finite() and 0 < value < 10**10 and value == amount and value == value.quantize(Decimal('.01')), 'Amount mismatch')
                require(row['currency'] == 'INR', 'Currency mismatch')
                method, gateway = row['payment_method'], row['payment_gateway']
                require(method in ('UPI','Credit Card','Debit Card','Net Banking','Wallet','COD'), 'Invalid method')
                require(gateway in ('Razorpay','PayU','Cashfree','Stripe','Internal'), 'Invalid gateway')
                require((method == 'COD') == (gateway == 'Internal'), 'Gateway mismatch')
                state, kind = row['payment_status'], row['transaction_type']
                require(state in ('Success','Failed','Pending','Cancelled') and kind in ('Payment','Refund'), 'Invalid transaction category')
                reason = row['failure_reason']
                require((isinstance(reason,str) and 0 < len(reason.strip()) <= 200) if state == 'Failed' else reason is None, 'Failure reason mismatch')
                for field in ('payment_date','created_at','updated_at'):
                    datetime.strptime(row[field], '%Y-%m-%d %H:%M:%S')
                require(order['order_date'] <= row['payment_date'] <= row['created_at'] <= row['updated_at'] <= order['updated_at'], 'Timestamp mismatch')
                if group:
                    require(group[-1]['payment_date'] <= row['payment_date'], 'Transaction chronology mismatch')
                if kind == 'Payment':
                    require(row['original_payment_id'] is None, 'Unexpected original ID')
                else:
                    original = next((p for p in group if p['payment_id'] == row['original_payment_id']), None)
                    require(type(row['original_payment_id']) is int and original is not None and original['transaction_type']=='Payment' and original['payment_status']=='Success', 'Invalid refund reference')
                    require(state == 'Success' and original['payment_amount']==row['payment_amount'] and original['payment_method']==method and original['payment_gateway']==gateway, 'Refund mismatch')
                counts[kind,state] += 1
                if state == 'Success':
                    totals[kind] += value
                group.append(row)
                require(len(group)<=2, 'Unexpected transaction count per order')
                row = next_row()
            require(bool(group), f'Missing transactions for order {oid}')
            pattern = [(p['transaction_type'],p['payment_status']) for p in group]
            paid = [('Payment','Success')]
            refunded = paid + [('Refund','Success')]
            retry = [('Payment','Failed')] + paid
            status = order['order_status']
            allowed = {'Delivered':[paid,retry], 'Returned':[refunded], 'Cancelled':[refunded,[('Payment','Cancelled')]], 'Pending':[[('Payment','Pending')]], 'Confirmed':[paid,[('Payment','Pending')]], 'Processing':[paid,[('Payment','Pending')]], 'Shipped':[paid,[('Payment','Pending')]]}
            require(pattern in allowed[status], f'Invalid settlement for order {oid}')
            if pattern == refunded:
                refunds[status] += 1
            for p in group:
                if p['payment_method']=='COD':
                    require(p['payment_status']==('Success' if status=='Delivered' else 'Pending'), 'COD status mismatch')
                    if status=='Delivered':
                        require(p['payment_date']==order['delivered_at'], 'COD collection date mismatch')
                elif status in ('Confirmed','Processing','Shipped'):
                    require(p['payment_status']=='Success', 'Prepaid settlement mismatch')
            if order_count % 100000 == 0:
                print(f'{order_count:,} orders | {payment_count:,} verified transactions')
        require(row is None, 'Extra or orphan payment records')
    require((order_count,payment_count,counts['Payment','Failed'],counts['Refund','Success'])==(2000000,2400000,220000,180000), 'Final count mismatch')
    require(refunds == {'Returned':100000,'Cancelled':80000}, 'Refund distribution mismatch')
    elapsed = time.perf_counter()-start
    print(f'Orders: {order_count:,} | Transactions: {payment_count:,}')
    print('Distribution:',dict(counts))
    print('Refunds by order status:',dict(refunds))
    print(f'Successful payments: INR {totals["Payment"]:,.2f}')
    print(f'Successful refunds: INR {totals["Refund"]:,.2f}')
    print(f'Net collected: INR {totals["Payment"]-totals["Refund"]:,.2f}')
    print(f'Elapsed: {elapsed:.2f}s | Throughput: {payment_count/elapsed:,.2f}/s')
    print('FINAL RESULT: ALL VERIFICATION CHECKS PASSED')

if __name__ == '__main__':
    main()
