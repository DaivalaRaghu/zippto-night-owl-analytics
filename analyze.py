from pathlib import Path
import json, sqlite3, re
import pandas as pd
ROOT = Path(__file__).resolve().parent
p = ROOT / 'data' / 'processed'
c = sqlite3.connect(':memory:')
orders = pd.read_csv(p/'clean_orders.csv')
assert orders.order_id.is_unique
orders.to_sql('orders', c, index=False)
pd.read_csv(p/'store_nights.csv').to_sql('store_nights', c, index=False)
a = pd.read_csv(ROOT/'data/raw/experiment_assignment.csv')
assert a.customer_id.is_unique
a.to_sql('assignments', c, index=False)
pd.DataFrame(json.loads((p/'audit.json').read_text()).items(),columns=['metric','value']).to_sql('audit',c,index=False)
c.execute('CREATE VIEW launch AS SELECT * FROM orders WHERE since_launch=1')
out = ROOT/'reports'; out.mkdir(exist_ok=True)
rows = []
for number, query in re.findall(r'-- Q(\d+)\n(.*?);', (ROOT/'business_questions.sql').read_text(), re.S):
    result = pd.read_sql_query(query,c)
    print(f'\nQ{number}\n{result.to_string(index=False)}')
    rows.append({'question':int(number),'answer':result.to_json(orient='records',double_precision=8),'sql':query})
pd.DataFrame(rows).to_csv(out/'answer_table.csv',index=False)
print('\nSaved reports/answer_table.csv')
