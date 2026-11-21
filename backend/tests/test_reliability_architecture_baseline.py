"""Synthetic observations of the frozen pre-repair implementation."""
import unittest
from app.services import grounding
from app.services.speaking_task import _build_context, _ContextFailure


class BaselineTests(unittest.TestCase):
    def test_unlisted_legitimate_agreement_is_rejected(self):
        with self.assertRaises(grounding.CorrectionRelationInvalid):
            grounding.related_correction('The lesson start early every day.',
                'The lesson starts early every day.', 'The lesson starts early every day.', 'Use starts.')

    def test_lexical_continuity_does_not_prove_meaning(self):
        for old, new in [('Anna helps Ben.', 'Ben helps Anna.'), ('She likes tea.', 'He likes tea.')]:
            grounding.related_correction(old, new, new, 'Change Anna Ben She He.')

    def test_unrelated_numbers_and_negation_are_rejected(self):
        for old, new in [('I work daily.', 'I travel daily.'), ('I work 2 hours.', 'I work 3 hours.'),
                         ('I do not work.', 'I do work.')]:
            with self.assertRaises(ValueError):
                grounding.related_correction(old, new, new, 'Change work travel hours not.')

    def test_gapped_range_exceeds_cap_after_exact_assembly(self):
        units=[('Anna studies English every morning with friends. '+('Useful practice helps learning. '*8)).rstrip() for _ in range(7)]
        text=' '.join(units); catalog={}; start=0
        for i, unit in enumerate(units):
            catalog[f'E{i+1}']={'start':start,'end':start+len(unit),'quote':unit};start+=len(unit)+1
        with self.assertRaises(_ContextFailure) as error:
            _build_context(text,catalog,['E1','E3','E5','E7'])
        self.assertEqual(error.exception.category,'CONTEXT_TOO_LONG')


if __name__=='__main__':unittest.main()
