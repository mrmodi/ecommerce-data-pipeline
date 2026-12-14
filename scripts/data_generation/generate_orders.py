"""Generate the clean two-million-order baseline using shared item logic."""
import csv
import json
import random
import time
from pathlib import Path
from datetime import datetime, timedelta
from collections import Counter
from bisect import bisect_right
from decimal import Decimal, ROUND_HALF_UP
from order_item_utils import get_item_count, generate_order_items, ITEM_COUNT_DISTRIBUTION

TOTAL_ORDERS=2_000_000
TOTAL_CUSTOMERS=500_000
TOTAL_PRODUCTS=100_000
TOTAL_ORDER_ITEMS=5_000_000
RANDOM_SEED=42
PROGRESS_INTERVAL=100_000
CURRENCY='INR'
START_DATE=datetime(2020,1,1)
REFERENCE_DATE=datetime(2026,12,1,23,59,59)
PROJECT_ROOT=Path(__file__).resolve().parents[2]
DATA_DIR=PROJECT_ROOT/'data'/'raw'
CUSTOMERS_FILE=DATA_DIR/'customers.csv'
PRODUCTS_FILE=DATA_DIR/'products.json'
OUTPUT_FILE=DATA_DIR/'orders.json'
TEMP_FILE=DATA_DIR/'orders.json.tmp'
CUSTOMER_SEGMENTS={'Non-buyer':(50000,0),'Occasional':(175000,1),'Regular':(175000,3),'Frequent':(75000,8),'VIP':(25000,20)}
ORDER_STATUS_COUNTS={'Delivered':1500000,'Cancelled':160000,'Returned':100000,'Shipped':80000,'Processing':60000,'Confirmed':60000,'Pending':40000}
SHIPPING_CHARGES=[0,4900,9900,14900,19900,29900]
SHIPPING_WEIGHTS=[50,20,15,10,4,1]
SHIPPING_SCENARIOS=['Same City','Same State','Different State']
SHIPPING_LOCATION_WEIGHTS=[85,10,5]
RECENT_ORDER_WINDOWS={'Pending':2,'Confirmed':3,'Processing':5,'Shipped':10}
SHIPPING_DELAY_HOURS=(1,72)
DELIVERY_DELAY_HOURS=(24,168)
RETURN_DELAY_HOURS=(24,360)
CANCELLATION_DELAY_HOURS=(1,72)
CONFIRMATION_DELAY_HOURS=(0,24)
PROCESSING_DELAY_HOURS=(1,48)
MAX_DELIVERY_LIFECYCLE_HOURS=240
MAX_RETURN_LIFECYCLE_HOURS=600
# Synthetic location reference, not an authoritative postal directory.
_LOCATION_ROWS={
'Gujarat':'Surat:395001,395007;Ahmedabad:380001,380015;Vadodara:390001,390007;Rajkot:360001,360005;Gandhinagar:382010,382016',
'Maharashtra':'Mumbai:400001,400050;Pune:411001,411004;Nagpur:440001,440010;Nashik:422001,422005;Thane:400601,400602',
'Rajasthan':'Jaipur:302001,302017;Udaipur:313001,313002;Jodhpur:342001,342003;Kota:324001,324005;Ajmer:305001,305004',
'Karnataka':'Bengaluru:560001,560034;Mysuru:570001,570004;Mangaluru:575001,575003;Hubballi:580020,580029',
'Tamil Nadu':'Chennai:600001,600017;Coimbatore:641001,641002;Madurai:625001,625020;Salem:636001,636004',
'Uttar Pradesh':'Lucknow:226001,226010;Kanpur:208001,208002;Noida:201301,201303;Agra:282001,282002;Varanasi:221001,221005',
'West Bengal':'Kolkata:700001,700019;Durgapur:713201,713216;Siliguri:734001,734003',
'Telangana':'Hyderabad:500001,500081;Warangal:506002,506007;Karimnagar:505001,505002',
'Madhya Pradesh':'Indore:452001,452010;Bhopal:462001,462016;Jabalpur:482001,482002;Gwalior:474001,474002',
'Punjab':'Ludhiana:141001,141002;Amritsar:143001,143002;Jalandhar:144001,144002',
'Kerala':'Kochi:682001,682016;Thiruvananthapuram:695001,695003;Kozhikode:673001,673004',
'Delhi':'New Delhi:110001,110011;Delhi:110006,110007',
'Haryana':'Gurugram:122001,122002;Faridabad:121001,121002;Panipat:132103,132104',
'Bihar':'Patna:800001,800020;Gaya:823001,823002;Muzaffarpur:842001,842002',
'Odisha':'Bhubaneswar:751001,751007;Cuttack:753001,753003;Rourkela:769001,769004'}
SHIPPING_LOCATIONS={state:{city:pins.split(',') for city,pins in (entry.split(':') for entry in rows.split(';'))} for state,rows in _LOCATION_ROWS.items()}
SHIPPING_STATES=list(SHIPPING_LOCATIONS)
SHIPPING_CITIES={s:list(c) for s,c in SHIPPING_LOCATIONS.items()}

def require(condition,message):
    if not condition:
        raise ValueError(message)

def load_customers():
    customers=[]
    ids=set()
    with CUSTOMERS_FILE.open(encoding='utf-8',newline='') as file:
        for row in csv.DictReader(file):
            cid=int(row['customer_id'])
            date=datetime.strptime(row['registration_date'],'%Y-%m-%d')
            city,state=row['city'],row['state']
            require(cid>0 and cid not in ids,f'Invalid or duplicate customer {cid}')
            require(START_DATE<=date<=REFERENCE_DATE,f'Invalid registration date {cid}')
            require(city in SHIPPING_LOCATIONS.get(state,{}),f'Invalid location {cid}')
            ids.add(cid)
            customers.append(dict(customer_id=cid,registration_date=date,city=city,state=state))
    require(len(customers)==TOTAL_CUSTOMERS,'Customer count mismatch')
    return sorted(customers,key=lambda c:c['customer_id'])

def load_products():
    with PRODUCTS_FILE.open(encoding='utf-8') as file:
        rows=json.load(file,parse_float=Decimal)
    require(isinstance(rows,list),'Expected product JSON array')
    products=[]
    ids=set()
    for row in rows:
        pid=row['product_id']
        price=Decimal(str(row['selling_price']))
        tax=Decimal(str(row['tax_rate']))
        date=datetime.strptime(row['created_at'],'%Y-%m-%d %H:%M:%S')
        require(type(pid) is int and pid>0 and pid not in ids,f'Invalid product ID {pid}')
        require(price.is_finite() and price>0,f'Invalid price {pid}')
        require(tax.is_finite() and 0<=tax<=100,f'Invalid tax {pid}')
        require(date<=REFERENCE_DATE,f'Invalid product date {pid}')
        ids.add(pid)
        products.append(dict(product_id=pid,selling_price_paise=int((price*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP)),tax_rate_basis_points=int((tax*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP)),created_at=date))
    require(len(products)==TOTAL_PRODUCTS,'Product count mismatch')
    return sorted(products,key=lambda p:(p['created_at'],p['product_id']))

def assign_customer_segments(customers):
    segments=[]
    for name,(count,weight) in CUSTOMER_SEGMENTS.items():
        segments.extend([(name,weight)]*count)
    require(len(segments)==len(customers),'Segment count mismatch')
    random.Random(RANDOM_SEED+1).shuffle(segments)
    for c,(name,weight) in zip(customers,segments):
        c.update(segment=name,purchase_weight=weight)
    return customers

def prepare_customer_selection(customers):
    eligible=sorted((c for c in customers if c['purchase_weight']>0),key=lambda c:(c['registration_date'],c['customer_id']))
    dates=[]; weights=[]; total=0
    for c in eligible:
        dates.append(c['registration_date']); total+=c['purchase_weight']; weights.append(total)
    require(total>0,'No eligible customers')
    return eligible,dates,weights

def select_customer(customers,registration_dates,cumulative_weights,latest_registration_date,rng):
    count=bisect_right(registration_dates,latest_registration_date)
    require(count>0,'No eligible customer')
    return customers[bisect_right(cumulative_weights,rng.randrange(cumulative_weights[count-1]),0,count)]

def prepare_product_selection(products):
    return [p['created_at'] for p in products]

def select_product(products,product_creation_dates,order_date,rng):
    count=bisect_right(product_creation_dates,order_date)
    require(count>0,'No eligible product')
    return products[rng.randrange(count)]

def prepare_order_statuses():
    statuses=[]
    for status,count in ORDER_STATUS_COUNTS.items():
        statuses.extend([status]*count)
    require(len(statuses)==TOTAL_ORDERS,'Status count mismatch')
    random.Random(RANDOM_SEED+2).shuffle(statuses)
    return statuses

def calculate_order_financials(items,shipping_charge_paise):
    require(bool(items) and shipping_charge_paise>=0,'Invalid items or shipping')
    subtotal=sum(i['subtotal_paise'] for i in items)
    discount=sum(i['discount_amount_paise'] for i in items)
    tax=sum(i['tax_amount_paise'] for i in items)
    total=subtotal-discount+tax+shipping_charge_paise
    require(total==sum(i['total_amount_paise'] for i in items)+shipping_charge_paise,'Financial mismatch')
    return dict(subtotal_paise=subtotal,discount_amount_paise=discount,tax_amount_paise=tax,shipping_charge_paise=shipping_charge_paise,total_amount_paise=total)

def paise_to_rupees(amount_paise):
    return amount_paise/100

def random_datetime(start_date,end_date,rng):
    require(start_date<=end_date,'Invalid date interval')
    return start_date+timedelta(seconds=rng.randint(0,int((end_date-start_date).total_seconds())))

def generate_order_date(order_status,earliest_order_date,rng):
    start=max(START_DATE,earliest_order_date); end=REFERENCE_DATE
    if order_status in RECENT_ORDER_WINDOWS:
        start=max(start,end-timedelta(days=RECENT_ORDER_WINDOWS[order_status]))
        if order_status=='Shipped': end-=timedelta(hours=1)
        elif order_status=='Processing': end-=timedelta(hours=1)
    else:
        hours={'Delivered':MAX_DELIVERY_LIFECYCLE_HOURS,'Returned':MAX_RETURN_LIFECYCLE_HOURS,'Cancelled':CANCELLATION_DELAY_HOURS[1]}[order_status]
        end-=timedelta(hours=hours)
    return random_datetime(start,end,rng)

def generate_event_timestamp(base_date,delay_range,rng):
    lo,hi=delay_range
    return random_datetime(base_date+timedelta(hours=lo),min(base_date+timedelta(hours=hi),REFERENCE_DATE),rng)

def generate_order_lifecycle(order_status,order_date,rng):
    shipped=delivered=None; updated=order_date
    if order_status in ('Confirmed','Processing','Cancelled'):
        delays={'Confirmed':CONFIRMATION_DELAY_HOURS,'Processing':PROCESSING_DELAY_HOURS,'Cancelled':CANCELLATION_DELAY_HOURS}
        updated=generate_event_timestamp(order_date,delays[order_status],rng)
    elif order_status in ('Shipped','Delivered','Returned'):
        shipped=updated=generate_event_timestamp(order_date,SHIPPING_DELAY_HOURS,rng)
        if order_status!='Shipped':
            delivered=updated=generate_event_timestamp(shipped,DELIVERY_DELAY_HOURS,rng)
            if order_status=='Returned': updated=generate_event_timestamp(delivered,RETURN_DELAY_HOURS,rng)
    elif order_status!='Pending': raise ValueError('Invalid status')
    return dict(order_date=order_date,shipped_at=shipped,delivered_at=delivered,updated_at=updated)

def validate_order_lifecycle(order_status,lifecycle):
    date,shipped,delivered,updated=(lifecycle[k] for k in ('order_date','shipped_at','delivered_at','updated_at'))
    require(START_DATE<=date<=updated<=REFERENCE_DATE,'Invalid order dates')
    if shipped is not None: require(date<=shipped<=updated,'Invalid shipping date')
    if delivered is not None: require(shipped is not None and shipped<=delivered<=updated,'Invalid delivery date')
    if order_status in ('Pending','Confirmed','Processing','Cancelled'): require(shipped is None and delivered is None,'Unexpected lifecycle dates')
    elif order_status=='Shipped': require(shipped is not None and delivered is None,'Invalid shipped lifecycle')
    elif order_status in ('Delivered','Returned'):
        require(shipped is not None and delivered is not None,'Missing lifecycle dates')
        if order_status=='Returned': require(updated>delivered,'Invalid return date')
    else: raise ValueError('Invalid status')
    return True

def format_timestamp(value):
    return None if value is None else value.strftime('%Y-%m-%d %H:%M:%S')

def prepare_shipping_alternatives():
    return ({s:[t for t in SHIPPING_STATES if t!=s] for s in SHIPPING_STATES},{s:{c:[d for d in cities if d!=c] for c in cities} for s,cities in SHIPPING_CITIES.items()})
ALTERNATIVE_STATES,ALTERNATIVE_CITIES=prepare_shipping_alternatives()

def generate_shipping_location(customer,rng):
    city,state=customer['city'],customer['state']
    scenario=rng.choices(SHIPPING_SCENARIOS,weights=SHIPPING_LOCATION_WEIGHTS,k=1)[0]
    if scenario=='Same State': city=rng.choice(ALTERNATIVE_CITIES[state][city])
    elif scenario=='Different State':
        state=rng.choice(ALTERNATIVE_STATES[state]); city=rng.choice(SHIPPING_CITIES[state])
    return dict(shipping_city=city,shipping_state=state,shipping_pincode=rng.choice(SHIPPING_LOCATIONS[state][city]),shipping_scenario=scenario)

def validate_shipping_location(customer,shipping_location):
    city,state,pin,scenario=(shipping_location[k] for k in ('shipping_city','shipping_state','shipping_pincode','shipping_scenario'))
    require(isinstance(pin,str) and len(pin)==6 and pin.isascii() and pin.isdigit(),'Invalid PIN')
    require(pin in SHIPPING_LOCATIONS.get(state,{}).get(city,[]),'Invalid shipping location')
    actual='Different State' if state!=customer['state'] else ('Same City' if city==customer['city'] else 'Same State')
    require(actual==scenario,'Shipping scenario mismatch')
    return True

def generate_shipping_charge(rng):
    return rng.choices(SHIPPING_CHARGES,weights=SHIPPING_WEIGHTS,k=1)[0]

def generate_order(order_id,order_status,customers,registration_dates,cumulative_weights,products,product_creation_dates,earliest_order_date,rng):
    require(1<=order_id<=TOTAL_ORDERS,'Invalid order ID')
    date=generate_order_date(order_status,earliest_order_date,rng)
    customer=select_customer(customers,registration_dates,cumulative_weights,date,rng)
    items=generate_order_items(order_id,date,products,product_creation_dates)
    financials=calculate_order_financials(items,generate_shipping_charge(rng))
    lifecycle=generate_order_lifecycle(order_status,date,rng)
    location=generate_shipping_location(customer,rng)
    validate_order_lifecycle(order_status,lifecycle)
    validate_shipping_location(customer,location)
    require(customer['registration_date']<=date and len(items)==get_item_count(order_id),'Invalid order relationship')
    order=dict(order_id=order_id,customer_id=customer['customer_id'],order_date=format_timestamp(date),order_status=order_status,subtotal=paise_to_rupees(financials['subtotal_paise']),discount_amount=paise_to_rupees(financials['discount_amount_paise']),tax_amount=paise_to_rupees(financials['tax_amount_paise']),shipping_charge=paise_to_rupees(financials['shipping_charge_paise']),total_amount=paise_to_rupees(financials['total_amount_paise']),currency=CURRENCY,shipping_city=location['shipping_city'],shipping_state=location['shipping_state'],shipping_pincode=location['shipping_pincode'],shipped_at=format_timestamp(lifecycle['shipped_at']),delivered_at=format_timestamp(lifecycle['delivered_at']),updated_at=format_timestamp(lifecycle['updated_at']))
    return order,dict(customer_segment=customer['segment'],item_count=len(items),shipping_scenario=location['shipping_scenario'],financials=financials)

def initialize_generation_stats():
    stats={k:0 for k in ('total_orders','total_order_items','total_subtotal_paise','total_discount_paise','total_tax_paise','total_shipping_paise','total_order_value_paise','null_shipped_at','null_delivered_at')}
    stats.update({k:Counter() for k in ('order_status_counts','customer_segment_counts','item_count_distribution','shipping_scenario_counts','shipping_charge_counts','shipping_state_counts','order_year_counts')})
    stats.update({k:None for k in ('min_order_value_paise','max_order_value_paise','earliest_order_date','latest_order_date')})
    return stats

def update_generation_stats(stats,order,metadata):
    f=metadata['financials']; stats['total_orders']+=1; stats['total_order_items']+=metadata['item_count']
    for key,value in [('order_status_counts',order['order_status']),('customer_segment_counts',metadata['customer_segment']),('item_count_distribution',metadata['item_count']),('shipping_scenario_counts',metadata['shipping_scenario']),('shipping_charge_counts',f['shipping_charge_paise']),('shipping_state_counts',order['shipping_state']),('order_year_counts',int(order['order_date'][:4]))]: stats[key][value]+=1
    for target,source in [('total_subtotal_paise','subtotal_paise'),('total_discount_paise','discount_amount_paise'),('total_tax_paise','tax_amount_paise'),('total_shipping_paise','shipping_charge_paise'),('total_order_value_paise','total_amount_paise')]: stats[target]+=f[source]
    for key,value,fn in [('min_order_value_paise',f['total_amount_paise'],min),('max_order_value_paise',f['total_amount_paise'],max),('earliest_order_date',order['order_date'],min),('latest_order_date',order['order_date'],max)]: stats[key]=value if stats[key] is None else fn(stats[key],value)
    stats['null_shipped_at']+=order['shipped_at'] is None
    stats['null_delivered_at']+=order['delivered_at'] is None

def format_duration(seconds):
    h,r=divmod(max(0,int(seconds)),3600); m,s=divmod(r,60)
    return f'{h:02}:{m:02}:{s:02}'

def report_generation_progress(generated_count,start_time):
    elapsed=time.perf_counter()-start_time; rate=generated_count/max(elapsed,1e-9)
    print(f'{generated_count:,}/{TOTAL_ORDERS:,} ({generated_count/TOTAL_ORDERS:.1%}) | {rate:,.0f}/s | ETA {format_duration((TOTAL_ORDERS-generated_count)/rate)}',flush=True)

def validate_generation_stats(stats):
    require(stats['total_orders']==TOTAL_ORDERS,'Order count mismatch')
    require(stats['total_order_items']==TOTAL_ORDER_ITEMS,'Item count mismatch')
    require(stats['order_status_counts']==Counter(ORDER_STATUS_COUNTS),'Status distribution mismatch')
    require(stats['item_count_distribution']==Counter(ITEM_COUNT_DISTRIBUTION),'Item distribution mismatch')
    require(stats['customer_segment_counts']['Non-buyer']==0,'Non-buyer order')
    nulls=sum(ORDER_STATUS_COUNTS[s] for s in ('Pending','Confirmed','Processing','Cancelled'))
    require(stats['null_shipped_at']==nulls and stats['null_delivered_at']==nulls+ORDER_STATUS_COUNTS['Shipped'],'NULL timestamp mismatch')
    require(stats['total_order_value_paise']==stats['total_subtotal_paise']-stats['total_discount_paise']+stats['total_tax_paise']+stats['total_shipping_paise'],'Aggregate financial mismatch')
    for key in ('order_status_counts','customer_segment_counts','item_count_distribution','shipping_scenario_counts','shipping_charge_counts','shipping_state_counts','order_year_counts'):
        require(sum(stats[key].values())==TOTAL_ORDERS,f'Distribution mismatch: {key}')
    return True

def generate_orders_json(customers,registration_dates,cumulative_weights,products,product_creation_dates,order_statuses,earliest_order_date,rng,stats):
    require(len(order_statuses)==TOTAL_ORDERS,'Status count mismatch')
    start=time.perf_counter(); count=0
    try:
        with TEMP_FILE.open('w',encoding='utf-8') as file:
            file.write('[\n')
            for oid,status in enumerate(order_statuses,1):
                order,meta=generate_order(oid,status,customers,registration_dates,cumulative_weights,products,product_creation_dates,earliest_order_date,rng)
                if oid>1: file.write(',\n')
                file.write(json.dumps(order,ensure_ascii=False,allow_nan=False,separators=(',',':')))
                update_generation_stats(stats,order,meta); count+=1
                if count%PROGRESS_INTERVAL==0: report_generation_progress(count,start)
            file.write('\n]\n')
        require(count==TOTAL_ORDERS,'Generated count mismatch')
        validate_generation_stats(stats)
        TEMP_FILE.replace(OUTPUT_FILE)
    except (Exception,KeyboardInterrupt):
        TEMP_FILE.unlink(missing_ok=True)
        raise
    return count,time.perf_counter()-start

def print_distribution(title,distribution,total_records,format_key=str):
    print(f'\n{title}:')
    for key,count in distribution.most_common(): print(f'  {format_key(key)}: {count:,} ({count/total_records:.2%})')

def print_generation_summary(stats,generated_count,elapsed_time):
    print('\nGENERATION SUMMARY')
    print(f'Orders: {generated_count:,} | Items: {stats["total_order_items"]:,}')
    for key,value in stats.items():
        if isinstance(value,Counter): print_distribution(key,value,generated_count,(lambda x:f'INR {x/100:.2f}') if key=='shipping_charge_counts' else str)
        elif key.endswith('_paise'): print(f'{key}: INR {Decimal(value)/100:,.2f}')
        else: print(f'{key}: {value}')
    print(f'Average order value: INR {Decimal(stats["total_order_value_paise"])/100/generated_count:,.2f}')
    print(f'Average items: {stats["total_order_items"]/generated_count:.2f}')
    print(f'File size: {OUTPUT_FILE.stat().st_size/1024**2:,.2f} MiB')
    print(f'Generation time: {format_duration(elapsed_time)} | {generated_count/max(elapsed_time,1e-9):,.2f} orders/s')
    print(f'Output: {OUTPUT_FILE}\nAggregate validation: PASSED')

def main():
    start=time.perf_counter()
    DATA_DIR.mkdir(parents=True,exist_ok=True)
    print(f'Generating {TOTAL_ORDERS:,} orders (seed {RANDOM_SEED})')
    customers=assign_customer_segments(load_customers()); products=load_products()
    eligible,dates,weights=prepare_customer_selection(customers); del customers
    product_dates=prepare_product_selection(products)
    earliest=max(START_DATE,dates[0],product_dates[0])
    statuses=prepare_order_statuses(); stats=initialize_generation_stats()
    print(f'Reference preparation: {time.perf_counter()-start:.2f}s')
    count,elapsed=generate_orders_json(eligible,dates,weights,products,product_dates,statuses,earliest,random.Random(RANDOM_SEED),stats)
    print_generation_summary(stats,count,elapsed)
    print(f'Total execution time: {format_duration(time.perf_counter()-start)}')

if __name__=='__main__':
    main()
