"""Listening: two generation calls at most, then one semantic batch. No retries."""
import json
from openai import APIError, AuthenticationError, RateLimitError, APITimeoutError

from app.core import generation_diagnostics as diag
from app.core import listening_diagnostics as observe
from app.services import listening_semantics as semantic
from app.services.listening_source import bind_script, listening_generation_messages
from app.services.exercise_design import LEVELS, difficulty_band, normalize, similarity


async def generate(client, selection, level, recent, scores, model):
    observe.note(semantic_verifier_called=False, candidate_count_verified=0,
        candidate_count_accepted=0, candidate_count_rejected=0, rejections={},
        retained_blueprint_types_after_verification=[])
    band = difficulty_band(scores)
    pending = []
    for attempt in range(1, 3):
        diag.begin_attempt(attempt)
        missing = [kind for kind in LEVELS[level][1] if not any(p.question.question_type == kind for p in pending)]
        # One semantic batch is reserved until after generation. We cannot know
        # semantic gaps yet; prioritize mechanically missing types, then the
        # least represented types when the existing history top-up is used.
        coverage = {kind: sum(p.question.question_type == kind for p in pending)
                    for kind in LEVELS[level][1]}
        requested = (missing or [kind for kind, count in coverage.items()
                                if count == min(coverage.values())]) if pending else None
        messages = listening_generation_messages(selection.text, level, recent, scores, attempt, requested)
        messages[0]['content'] += (
            ' Supported paraphrases, synonyms and contextual definitions are allowed; lexical overlap is not proof of support. '
            'Match actual question meaning to its type: Detail is an explicitly stated fact/event; Main Idea concerns the full script, '
            'not a stated plan or incidental event; Vocabulary tests an expression actually in the script in context; '
            'Cause/Effect requires a genuine relationship with correct direction; Inference is licensed but not directly stated. '
            'Exactly one defensible option must answer each question; do not create semantically equivalent distractors.'
        )
        if pending:
            messages.append({'role': 'user', 'content': json.dumps({
                'top_up_only': bool(requested), 'missing_types': missing,
                'candidate_coverage_by_type': coverage,
                'already_pending_questions': [p.question.question for p in pending],
                'request': 'Use the same server script. Pending candidates have not been semantically verified. Supply independent alternatives only for requested types. Prioritize missing coverage, then least represented types. For Main Idea, cover the entire conversation or narrative, not a plan/detail; make every distractor clearly incompatible with that global topic. Never replace script or repair keys.'})})
        diag.stage('PROVIDER_CALL'); diag.provider(started=True)
        try:
            response = await client.chat.completions.create(model=model, messages=messages,
                response_format={'type': 'json_object'}, max_tokens=6000, temperature=.8)
            diag.provider(returned=True, status='success')
        except AuthenticationError:
            diag.provider(status='authentication_error')
            raise RuntimeError('OpenAI authentication failed. Check server configuration.') from None
        except RateLimitError:
            diag.provider(status='rate_limited')
            raise RuntimeError('OpenAI rate limit reached. Please try again later.') from None
        except APIError as exc:
            diag.provider(status='timeout' if isinstance(exc, APITimeoutError) else 'api_error')
            # No hidden retries, schema downgrade or fourth logical call.
            raise RuntimeError('Listening exercise generation unavailable.') from None
        try:
            diag.stage('PROVIDER_ENVELOPE')
            choice = response.choices[0]; message = choice.message
            if getattr(message, 'refusal', None) or getattr(choice, 'finish_reason', None) in ('length', 'content_filter'):
                raise diag.invalid('Listening provider unavailable.', 'PROVIDER_CONTRACT_FAILURE')
            data = semantic.strict_json(message.content)
            diag.stage('CANDIDATE_VALIDATION')
            rows = data.get('questions') if isinstance(data, dict) else None
            diag.counts(candidate_count_returned=len(rows) if isinstance(rows, list) else 0)
            fixed = bind_script(data, selection)
            batch = semantic.prepare(fixed, selection.text, level, band, requested)
            pending.extend(p for p in batch if not any(normalize(p.question.question) == normalize(old.question.question) for old in pending))
            pending = pending[:semantic.MAX_BATCH]
            diag.counts(candidate_count_retained=len(pending))
            diag.retained_types([p.question.question_type for p in pending])
            missing = [kind for kind in LEVELS[level][1] if not any(p.question.question_type == kind for p in pending)]
            repeated = any(similarity(p.question.question, old) >= .82 or normalize(p.question.question) == normalize(old)
                           for p in pending for old in recent[:40])
            if not missing and (not repeated or attempt == 2): break
        except (ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
            if diag.at_stage('PROVIDER_ENVELOPE'):
                diag.provider(status='malformed_response')
                diag.reject('MALFORMED_PROVIDER_ENVELOPE', scope='attempt')
            else: diag.rejected_exception(exc, scope='attempt')
    if any(not any(p.question.question_type == kind for p in pending) for kind in LEVELS[level][1]):
        raise diag.invalid('Listening blueprint unavailable.', 'BLUEPRINT_MISMATCH')
    approved = await semantic.verify(client, model, pending, selection.text)
    diag.stage('FINAL_SET_VALIDATION')
    result = semantic.finalize(approved, selection.text, level, band, recent)
    repeated = sum(any(similarity(q.question, old) >= .82 or normalize(q.question) == normalize(old) for old in recent[:40]) for q in result.questions)
    diag.stage('HISTORY_PREFERENCE'); diag.counts(history_similar_questions=repeated)
    diag.note(hard_valid_fallback_existed=bool(repeated), fallback_used=bool(repeated))
    return result
