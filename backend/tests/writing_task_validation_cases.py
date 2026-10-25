"""Synthetic task mutations shared with actual frontend validators; no Student data."""
import copy


def cases():
    base = dict(version=1, action_id='00000000-0000-0000-0000-000000000001',
                material_id='00000000-0000-0000-0000-000000000002', level='B1', task_type='OPEN_RESPONSE',
                objective='Describe a synthetic observation.',
                requirements=[dict(id='R1', text='Describe what you can see.', kind='SEMANTIC'),
                              dict(id='R2', text='Explain one reason.', kind='SEMANTIC')],
                word_policy=dict(minimum_submit=20, recommended=[80, 120]))
    result=[]
    def add(name, edit):
        task=copy.deepcopy(base);edit(task);result.append(dict(name=name, task=task))
    add('valid', lambda t: None)
    uuids=['00000000-0000-0000-0000-000000000000','ffffffff-ffff-ffff-ffff-ffffffffffff',
           '12345678-1234-1234-1234-123456789abc','12345678-1234-8234-f234-123456789abc',
           'not-a-uuid','12345678-1234-1234-1234-123456789ABC',
           '00000000-0000-0000-0000-000000000001\n','00000000000000000000000000000001',
           '{00000000-0000-0000-0000-000000000001}','urn:uuid:00000000-0000-0000-0000-000000000001',
           ' 00000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000001x',None,1,True]
    for key in ('action_id','material_id'):
        for i,value in enumerate(uuids):add(f'{key}_{i}',lambda t,k=key,v=value:t.update({k:v}))
    pairs=[('same','same'),('Read','READ'),('Straße','STRASSE'),('ς','σ'),('ı','i'),('\u1c89','\u1c8a'),
           ('é','e\u0301'),('ß','ss'),('ﬃ','ffi'),('İ','i\u0307'),('İ','i'),('𐐀','𐐨'),
           ('Ꭰ','ꭰ'),('東京','京都'),('😀','😃'),('read',' read'),('Ａ','A'),('а','a')]
    for i,(a,b) in enumerate(pairs):
        add(f'pair_{i}',lambda t,a=a,b=b:t.update(requirements=[dict(id='R1',kind='SEMANTIC',text=a),dict(id='R2',kind='SEMANTIC',text=b)]))
    for n in (0,1,2,3,4,5):
        add(f'count_{n}',lambda t,n=n:t.update(requirements=[dict(id=f'R{i+1}',kind='SEMANTIC',text=f'Explain observation {i+1}.') for i in range(n)]))
    for i,value in enumerate(['x'*200,'x'*201,'😀'*200,'😀'*201,'', ' ',None,1]):
        add(f'text_{i}',lambda t,v=value:t['requirements'][0].update(text=v))
    add('wrong_requirement_id',lambda t:t['requirements'][0].update(id='R2'))
    add('wrong_requirement_kind',lambda t:t['requirements'][0].update(kind='OTHER'))
    return result
