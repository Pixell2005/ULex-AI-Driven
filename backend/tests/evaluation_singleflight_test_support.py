"""RPC fixture for existing route tests. PostgreSQL semantics are tested separately."""

from threading import Lock

from app.routes import evaluate
from app.services import speaking_lifecycle, speaking_state


class EvaluationRpcFixture:
    def __init__(self):
        self.running = {}
        self.lock = Lock()

    def __call__(self, operation, params):
        sid = params['p_session']
        token = params['p_token']
        with self.lock:
            if operation == 'claim_practice_evaluation':
                if sid in self.running:
                    return {'status': 'BUSY'}
                self.running[sid] = token
                return {'status': 'ACQUIRED', 'fence': 1}
            if self.running.get(sid) != token or params['p_fence'] != 1:
                return {'status': 'LOST'}
            if operation == 'touch_practice_evaluation':
                return {'status': 'TOUCHED'}
            if operation == 'finish_practice_evaluation':
                del self.running[sid]
                return {'status': 'FINISHED'}
            assert operation == 'complete_claimed_evaluation'
            filters = {'id': sid, 'student_id': params['p_owner'], 'score': None}
            binding = params['p_binding']
            if binding['skill'] == 'speaking':
                filters.update({'skill': 'speaking', speaking_lifecycle.FILTER: None,
                                speaking_state.FILTER: binding['receipt']})
            try:
                saved = evaluate.supabase_update_one(table='practice_sessions', filters=filters, data=params['p_payload'])
            finally:
                del self.running[sid]
            return {'status': 'COMPLETED' if saved else 'LOST'}
