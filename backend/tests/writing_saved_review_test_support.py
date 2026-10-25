"""In-memory committed rows and canonical reads for pre-binding route fixtures."""
import copy
def commit(row):
    def update(**kwargs):
        assert kwargs['table']=='practice_sessions'
        assert kwargs['filters']['id']==row['id'] and kwargs['filters']['student_id']==row['student_id']
        assert kwargs['filters']['score'] is None and row['score'] is None
        row.update(copy.deepcopy(kwargs['data']))
        return copy.deepcopy(row)
    return update
def read(row,envelope):
    def select(table,*args,**kwargs):
        if table=='practice_sessions':return copy.deepcopy(row)
        if table=='exercise_questions':return {'id':'synthetic-question','question_text':envelope['question']}
        raise AssertionError('unexpected fixture read')
    return select
