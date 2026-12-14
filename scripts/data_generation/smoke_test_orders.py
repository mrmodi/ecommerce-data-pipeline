"""Exercise 31: test all seven statuses without writing production data."""
import json
import random
import time
from datetime import datetime
from decimal import Decimal
from collections import Counter
import generate_orders as g
import order_item_utils as u

TEST_ORDERS_PER_STATUS=10
TEST_RANDOM_SEED=42
TEST_ORDER_STATUSES=['Pending','Confirmed','Processing','Shipped','Delivered','Cancelled','Returned']
TOTAL_TEST_ORDERS=70
EXPECTED_ORDER_FIELDS=set('order_id customer_id order_date order_status subtotal discount_amount tax_amount shipping_charge total_amount currency shipping_city shipping_state shipping_pincode shipped_at delivered_at updated_at'.split())
TIMESTAMP_FORMAT='%Y-%m-%d %H:%M:%S'

def main():
    if not __debug__: raise RuntimeError('Do not run tests with -O')
    start=time.perf_counter()
    print('E-COMMERCE ORDER GENERATOR - SMOKE TEST')
    customers=g.assign_customer_segments(g.load_customers())
    products=g.load_products()
    lookup={c['customer_id']:c for c in customers}
    product_lookup={p['product_id']:p for p in products}
    eligible,dates,weights=g.prepare_customer_selection(customers)
    product_dates=g.prepare_product_selection(products)
    earliest=max(g.START_DATE,dates[0],product_dates[0])
    print(f'Customers: {len(customers):,}; products: {len(products):,}; eligible customers: {len(eligible):,}')
    print(f'Reference preparation: {time.perf_counter()-start:.2f}s')
    stats=g.initialize_generation_stats(); results=Counter(); rng=random.Random(TEST_RANDOM_SEED)
    # Spread IDs across the production range to exercise all item counts.
    ids=[1+i*(g.TOTAL_ORDERS-1)//(TOTAL_TEST_ORDERS-1) for i in range(TOTAL_TEST_ORDERS)]
    sample=None
    for index,oid in enumerate(ids):
        status=TEST_ORDER_STATUSES[index//TEST_ORDERS_PER_STATUS]
        order,meta=g.generate_order(oid,status,eligible,dates,weights,products,product_dates,earliest,rng)
        date=datetime.strptime(order['order_date'],TIMESTAMP_FORMAT)
        items=u.generate_order_items(oid,date,products,product_dates)
        assert set(order)==EXPECTED_ORDER_FIELDS
        assert order['order_id']==oid and order['order_status']==status and order['currency']=='INR'
        customer=lookup[order['customer_id']]
        assert customer['registration_date']<=date and customer['segment']!='Non-buyer'
        assert len(items)==meta['item_count']==u.get_item_count(oid)
        assert all(product_lookup[i['product_id']]['created_at']<=date for i in items)
        results['Structure and relationships']+=1
        subtotal,discount,tax,shipping,total=(Decimal(str(order[k])) for k in ('subtotal','discount_amount','tax_amount','shipping_charge','total_amount'))
        assert all(v.is_finite() and v>=0 for v in (subtotal,discount,tax,shipping,total))
        assert discount<=subtotal and total==subtotal-discount+tax+shipping
        for amount,key in [(subtotal,'subtotal_paise'),(discount,'discount_amount_paise'),(tax,'tax_amount_paise')]: assert amount*100==sum(i[key] for i in items)
        assert total*100==sum(i['total_amount_paise'] for i in items)+shipping*100
        assert shipping*100 in g.SHIPPING_CHARGES
        results['Financial calculations']+=1
        lifecycle={k:datetime.strptime(order[k],TIMESTAMP_FORMAT) if order[k] is not None else None for k in ('order_date','shipped_at','delivered_at','updated_at')}
        assert g.validate_order_lifecycle(status,lifecycle)
        location={k:order[k] for k in ('shipping_city','shipping_state','shipping_pincode')}
        location['shipping_scenario']=meta['shipping_scenario']
        assert g.validate_shipping_location(customer,location)
        results['Lifecycle and shipping']+=1
        assert items==u.generate_order_items(oid,date,products,product_dates)
        assert json.loads(json.dumps(order,allow_nan=False))==order
        results['Determinism and JSON']+=1
        g.update_generation_stats(stats,order,meta)
        if sample is None: sample=order
    assert stats['total_orders']==TOTAL_TEST_ORDERS
    assert stats['order_status_counts']==Counter({s:10 for s in TEST_ORDER_STATUSES})
    assert stats['total_order_items']==sum(u.get_item_count(oid) for oid in ids)
    assert stats['null_shipped_at']==40 and stats['null_delivered_at']==50
    assert stats['total_order_value_paise']==stats['total_subtotal_paise']-stats['total_discount_paise']+stats['total_tax_paise']+stats['total_shipping_paise']
    print('\nSMOKE TEST FINAL REPORT')
    for key,count in results.items(): print(f'{key}: {count}/{TOTAL_TEST_ORDERS} PASSED')
    print('Statuses:',dict(stats['order_status_counts']))
    print('Item count distribution:',dict(stats['item_count_distribution']))
    print('Total items:',stats['total_order_items'])
    print('NULL shipped_at:',stats['null_shipped_at'])
    print('NULL delivered_at:',stats['null_delivered_at'])
    print('Sample order:',json.dumps(sample,indent=2))
    print(f'Elapsed: {time.perf_counter()-start:.2f}s')
    print('Production dataset written: NO')
    print('FINAL RESULT: ALL SMOKE TEST CHECKS PASSED')

if __name__=='__main__':
    main()
