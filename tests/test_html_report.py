"""Observable report invariants, not wording snapshots."""
import importlib.util
import re
import tempfile
import unittest
from pathlib import Path

SCRIPT=Path(__file__).resolve().parents[1]/'skills/unforget/scripts/html_report.py'
spec=importlib.util.spec_from_file_location('html_report',SCRIPT)
h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
HEADER='<!-- unforget-format: v2 -->\n## Audit\n| # | Target | Finding | Urgency | Status |\n|---|---|---|---|---|\n'

class LedgerHelpers:
    """Temp-ledger helpers shared by the test classes (a mixin, so no class inherits another's tests)."""
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'UNFORGET.md'
    def load(self,rows,header=HEADER):
        self.path.write_text(header+rows);return h.read_ledger(self.path)
    def args(self,*flags):
        a=h.parser().parse_args(['--file',str(self.path),'--output',str(Path(self.tmp.name)/'report.html'),*flags]);a.sort=a.sort.split(',');a.columns=a.columns.split(',');return a

class ReportTests(LedgerHelpers, unittest.TestCase):
    def test_owed_this_blocks_even_if_code_done(self):
        rows,_,_=self.load('| A48a | 🚢 THIS | Code repaired | 🟡 HIGH | @status:done-unverified @verified:code |\n| A48b | THIS | Closed | HIGH | @status:done-verified @verified:device |')
        selected=h.select(rows,self.args());self.assertEqual([r['id'] for r in selected],['A48a']);self.assertTrue(selected[0]['blocker'])
    def test_status_quote_in_finding_is_not_status(self):
        rows,_,_=self.load('| A1 | NEXT | Sibling @status:done-verified | LOW | @status:open |')
        self.assertEqual(rows[0]['status'],'open')
    def test_status_before_extra_column_no_trailing_pipe(self):
        header=HEADER.replace('Status |','Status | 1-Star Risk |').replace('|---|---|---|---|---|','|---|---|---|---|---|---|')
        rows,_,_=self.load('| MI-08 | THIS | item | HIGH | @status:open | None',header)
        self.assertEqual(rows[0]['status'],'open')
    def test_other_tables_are_not_obligations(self):
        rows,_,_=self.load('| A1 | THIS | item | HIGH | @status:open |\n\n| ID | Why |\n|---|---|\n| A1 | duplicate summary |')
        self.assertEqual(len(rows),1)
    def test_malformed_rejected(self):
        with self.assertRaises(ValueError):self.load('| A1 | THIS | missing cells |')
    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):self.load('| A1 | THIS | one | HIGH | @status:open |\n| A1 | NEXT | two | LOW | @status:open |')
    def test_escaped_pipe_preserved(self):
        rows,_,_=self.load('| A1 | NEXT | A \\| B | LOW | @status:open |')
        self.assertIn('\\|',rows[0]['finding'])
    def test_this_in_finding_does_not_gate_phase_ledger(self):
        rows,_,_=self.load('| MI-18 | THIS is a quote | 4 | @status:open |','<!-- unforget-format: v2 -->\n| ID | Finding | Phase | Status |\n|---|---|---|---|\n')
        self.assertFalse(rows[0]['blocker'])
    def test_compact_this(self):
        rows,_,_=self.load('| A1 | **🔴 THIS · An item** | HIGH | @status:open |','<!-- unforget-format: v2 -->\n| # | Finding | Urgency | Status |\n|---|---|---|---|\n')
        self.assertTrue(rows[0]['blocker'])
    def test_legacy_partial_and_unknown_stay_visible(self):
        rows,_,warnings=self.load('| A1 | NEXT | item | LOW | Fixed; device owed |\n| A2 | NEXT | item | LOW | verified |\n| A3 | NEXT | item | LOW | Fixed |')
        self.assertEqual([r['id'] for r in h.select(rows,self.args())],['A1','A2']);self.assertTrue(warnings)
    def test_explicit_status_overrides_view(self):
        rows,_,_=self.load('| A1 | NEXT | item | LOW | @status:done-verified @verified:device |')
        self.assertEqual(len(h.select(rows,self.args('--status','done-verified'))),1)
    def test_custom_sort_and_unknown_last(self):
        rows,_,_=self.load('| A1 | NEXT | one | LOW | @status:open |\n| A2 | NEXT | two | HIGH | @status:open |\n| A3 | NEXT | three | — | @status:open |')
        h.annotate(rows,{'UNFORGET.md::A1':{'ux':'severe','ux_basis':'Recorded data loss.'}})
        self.assertEqual([r['id'] for r in h.select(rows,self.args('--sort','ux,urgency'))],['A1','A2','A3'])
    def test_abbreviated_urgency_header_and_critical_value(self):
        rows,_,_=self.load('| A1 | NEXT | one | HIGH | @status:open |\n| A2 | NEXT | two | CRIT | @status:open |\n| A3 | NEXT | three | MED | @status:open |', HEADER.replace('Urgency', 'Urg'))
        selected=h.select(rows,self.args())
        self.assertEqual([r['id'] for r in selected],['A2','A1','A3'])
        self.assertEqual([r['urgency'] for r in selected],['critical','high','medium'])
    def test_annotations_cannot_fake_closure(self):
        rows,_,_=self.load('| A1 | THIS | one | HIGH | @status:open |')
        with self.assertRaises(ValueError):h.annotate(rows,{'UNFORGET.md::A1':{'status':'done-verified'}})
        with self.assertRaises(ValueError):h.annotate(rows,{'UNFORGET.md::A1':{'ux':'severe'}})
    def test_filters_dont_erase_input_blocker_count_and_html_is_escaped(self):
        rows,sources,_=self.load('| A1 | THIS | private | HIGH | @status:open |\n| A2 | NEXT | <script>alert(1)</script> @@ROWS@@ | LOW | @status:open |')
        args=self.args('--target','NEXT');selected=h.select(rows,args)
        output=h.render(selected,[sources],[],args,1)
        self.assertIn('1 recorded release blockers across',output)
        self.assertNotIn('<script>alert(1)</script>',output)
        self.assertIn('&lt;script&gt;',output);self.assertIn('@@ROWS@@',output)
    def test_reviewed_subset_and_empty_results(self):
        rows,_,_=self.load('| A1 | THIS | one | HIGH | @status:open |\n| A2 | NEXT | two | LOW | @status:open |')
        self.assertEqual([r['id'] for r in h.select(rows,self.args('--id','A2'))],['A2'])
        self.assertEqual(h.select(rows,self.args('--query','does not exist')),[])



HEADER_RATED='<!-- unforget-format: v2 -->\n## Audit\n| # | Target | Finding | Urgency | ROI | Fix Effort | Status |\n|---|---|---|---|---|---|---|\n'

class LimitAndFilterTests(LedgerHelpers, unittest.TestCase):
    def rated(self,rows):
        return self.load(rows,HEADER_RATED)[0]
    def test_limit_caps_rows_and_reports_matched(self):
        rows=self.rated('| A1 | NEXT | a | HIGH | Good | Small | @status:open |\n| A2 | NEXT | b | MED | Good | Small | @status:open |\n| A3 | NEXT | c | LOW | Good | Small | @status:open |')
        a=self.args('--limit','2');selected=h.select(rows,a)
        self.assertEqual([r['id'] for r in selected],['A1','A2'])
        self.assertEqual((a.select_info['matched'],a.select_info['shown'],a.select_info['extra_blockers']),(3,2,0))
    def test_limit_never_hides_a_release_blocker(self):
        rows=self.rated('| A1 | NEXT | a | HIGH | Good | Small | @status:open |\n| A2 | NEXT | b | HIGH | Good | Small | @status:open |\n| A3 | THIS | blocker | LOW | Good | Small | @status:open |')
        a=self.args('--limit','1','--sort','urgency');selected=h.select(rows,a)
        self.assertEqual([r['id'] for r in selected],['A1','A3'])
        self.assertEqual(a.select_info['extra_blockers'],1)
    def test_tie_at_the_cut_goes_to_the_faster_fix(self):
        rows=self.rated('| A1 | NEXT | a | HIGH | Good | Large | @status:open |\n| A2 | NEXT | b | HIGH | Good | Trivial | @status:open |')
        self.assertEqual([r['id'] for r in h.select(rows,self.args('--limit','1','--sort','urgency'))],['A2'])
    def test_effort_filter_and_unclassified_count(self):
        rows=self.rated('| A1 | NEXT | a | HIGH | Good | Trivial | @status:open |\n| A2 | NEXT | b | HIGH | Good | Small-Med | @status:open |\n| A3 | NEXT | c | HIGH | Good | Done | @status:open |\n| A4 | NEXT | d | HIGH | Good | 🟢 Triv | @status:open |')
        a=self.args('--effort','trivial');selected=h.select(rows,a)
        self.assertEqual(sorted(r['id'] for r in selected),['A1','A4'])
        self.assertEqual(a.select_info['unclassified']['effort'],1)
        self.assertEqual([r['id'] for r in h.select(rows,self.args('--effort','unrated'))],['A3'])
        self.assertEqual([r['id'] for r in h.select(rows,self.args('--effort','small'))],['A2'])
    def test_roi_filter_and_sort(self):
        rows=self.rated('| A1 | NEXT | a | HIGH | 🟢 Good | Small | @status:open |\n| A2 | NEXT | b | HIGH | 🟠 Excellent | Small | @status:open |\n| A3 | NEXT | c | HIGH | 🔵 High | Small | @status:open |')
        self.assertEqual([r['id'] for r in h.select(rows,self.args('--sort','roi'))],['A2','A1','A3'])
        a=self.args('--roi','excellent');self.assertEqual([r['id'] for r in h.select(rows,a)],['A2'])
        self.assertEqual(a.select_info['unclassified']['roi'],1)
    def test_cut_note_is_visible_not_collapsed(self):
        rows=self.rated('| A1 | NEXT | a | HIGH | Good | Small | @status:open |\n| A2 | NEXT | b | LOW | Good | Small | @status:open |')
        a=self.args('--limit','1');page=h.render(h.select(rows,a),[],[],a,0)
        shown=page.find('Past the limit of 1: 1');collapsed=page.find('<summary>Criteria')   # the accounting line, still above the fold
        self.assertNotEqual(shown,-1);self.assertLess(shown,collapsed)
    def test_no_limit_means_no_cap(self):
        rows=self.rated('| A1 | NEXT | a | HIGH | Good | Small | @status:open |\n| A2 | NEXT | b | LOW | Good | Small | @status:open |')
        a=self.args();self.assertEqual(len(h.select(rows,a)),2);self.assertEqual(a.select_info['matched'],2)



def registry_readme(*pairs):
    rows=''.join(f'| {k} | {v} |\n' for k,v in pairs)
    return ('# Ledgers\n\n<!-- unforget-registry:begin -->\n\n**Global**\n\n| key | value |\n|---|---|\n'
            + rows + '\n<!-- unforget-registry:end -->\n')

class VocabularyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.dir=Path(self.tmp.name);self.path=self.dir/'UNFORGET.md'
    def load(self,rows,header,*pairs):
        if pairs:(self.dir/'README.md').write_text(registry_readme(*pairs))
        self.path.write_text(header+rows);return h.read_ledger(self.path)
    def args(self,*flags):
        a=h.parser().parse_args(['--file',str(self.path),'--output',str(self.dir/'r.html'),*flags]);a.sort=a.sort.split(',');a.columns=a.columns.split(',');return a
    SIZE='<!-- unforget-format: v2 -->\n## Audit\n| # | Target | Finding | Urgency | Size | Value | Status |\n|---|---|---|---|---|---|---|\n'
    ROWS='| A1 | NEXT | a | HIGH | XS | High | @status:open |\n| A2 | NEXT | b | HIGH | L | Low | @status:open |\n| A3 | NEXT | c | HIGH | M | High | @status:open |'
    def test_project_words_and_columns_classify_rows(self):
        rows,_,warnings=self.load(self.ROWS,self.SIZE,('report_effort_column','Size'),('report_roi_column','Value'),
                                  ('report_effort_words','XS=trivial, S=small, M=medium, L=large'),('report_roi_words','High=good, Low=poor'))
        a=self.args('--effort','trivial');self.assertEqual([r['id'] for r in h.select(rows,a)],['A1'])
        self.assertEqual(a.select_info['unclassified']['effort'],0)
        self.assertEqual([r['id'] for r in h.select(rows,self.args('--roi','good'))],['A1','A3'])
        self.assertTrue(any('Project vocabulary' in w for w in warnings))
    def test_without_registry_the_same_rows_are_unclassified(self):
        rows,_,_=self.load(self.ROWS,self.SIZE)   # negative control: no README, no mapping
        a=self.args('--effort','trivial');self.assertEqual(h.select(rows,a),[])
        self.assertEqual(a.select_info['unclassified']['effort'],3)
    def test_project_word_overrides_builtin(self):
        hdr='<!-- unforget-format: v2 -->\n## Audit\n| # | Target | Finding | Urgency | Fix Effort | Status |\n|---|---|---|---|---|---|\n'
        rows,_,_=self.load('| A1 | NEXT | a | HIGH | Small | @status:open |',hdr,('report_effort_words','Small=trivial'))
        self.assertEqual([r['id'] for r in h.select(rows,self.args('--effort','trivial'))],['A1'])
    def test_bad_entries_are_reported_not_applied(self):
        hdr='<!-- unforget-format: v2 -->\n## Audit\n| # | Target | Finding | Urgency | Fix Effort | Status |\n|---|---|---|---|---|---|\n'
        rows,_,warnings=self.load('| A1 | NEXT | a | HIGH | XS | @status:open |',hdr,('report_effort_words','XS=tiny, S'))
        self.assertTrue(any('ignored XS=tiny, S' in w for w in warnings))
        self.assertEqual(h.select(rows,self.args('--effort','trivial')),[])
    def test_vocabulary_survives_a_rewritten_source_path(self):
        rows,_,_=self.load(self.ROWS,self.SIZE,('report_effort_column','Size'),('report_effort_words','XS=trivial'))
        for r in rows: r['source']='UNFORGET.md'   # what examples/generate_html.py does
        self.assertEqual([r['id'] for r in h.select(rows,self.args('--effort','trivial'))],['A1'])
    def test_internal_path_key_never_reaches_the_page(self):
        rows,_,_=self.load(self.ROWS,self.SIZE)
        for r in rows: r['source']='UNFORGET.md'
        a=self.args();page=h.render(h.select(rows,a),[],[],a,0)
        self.assertNotIn(self.tmp.name.casefold(),page.casefold())   # the page lowercases its search text
        self.assertEqual(h.select(rows,self.args('--query',Path(self.tmp.name).name)),[])
    def test_punctuated_project_words_are_text_not_patterns(self):
        rows,_,_=self.load('| A1 | NEXT | a | HIGH | M+ | @status:open |\n| A2 | NEXT | b | HIGH | (S) | @status:open |\n| A3 | NEXT | c | HIGH | MMM | @status:open |',
                           self.SIZE.replace('| Value ','').replace('|---|---|---|---|---|---|---|','|---|---|---|---|---|---|'),
                           ('report_effort_column','Size'),('report_effort_words','M+=large, (S)=small'))
        self.assertEqual([r['id'] for r in h.select(rows,self.args('--effort','large'))],['A1'])
        self.assertEqual([r['id'] for r in h.select(rows,self.args('--effort','small'))],['A2'])
        a=self.args('--effort','large');h.select(rows,a);self.assertEqual(a.select_info['unclassified']['effort'],1)  # MMM
    def test_malformed_registry_is_reported_not_silently_ignored(self):
        (self.dir/'README.md').write_text('<!-- unforget-registry:begin -->\n| report_effort_words | XS=trivial |\n')  # no end marker
        self.path.write_text(self.SIZE+self.ROWS)
        _,_,warnings=h.read_ledger(self.path)
        self.assertTrue(any('registry unreadable' in w for w in warnings))
    def test_vocabulary_does_not_leak_into_query(self):
        hdr='<!-- unforget-format: v2 -->\n## Audit\n| # | Target | Finding | Urgency | Fix Effort | Status |\n|---|---|---|---|---|---|\n'
        rows,_,_=self.load('| A1 | NEXT | a | HIGH | Small | @status:open |',hdr,('report_effort_words','Zebra=trivial'))
        self.assertEqual(h.select(rows,self.args('--query','zebra')),[])


class ActionReportTests(LedgerHelpers, unittest.TestCase):
    def test_project_names_do_not_leak_between_inputs(self):
        rows,_,_=self.load('| A1 | NEXT | USER ACTION: confirm account setting | HIGH | @status:open |')
        row=rows[0]
        h.prepare_presentation(rows,{str(self.path.resolve().parent):{'user_name':'Morgan','user_label':'name'}})
        self.assertEqual(row['owner'],'Morgan');self.assertEqual(row['owner_source'],'recorded')
        rows,_,_=self.load('| A1 | NEXT | Needs account access | HIGH | @status:open |')
        h.prepare_presentation(rows)
        self.assertEqual(rows[0]['owner'],'You');self.assertEqual(rows[0]['owner_source'],'suggested')
        self.assertNotIn('Morgan',str(rows))
    def test_unknown_is_unassigned_not_user(self):
        rows,_,_=self.load('| A1 | NEXT | Product discussion | HIGH | @status:open |')
        h.prepare_presentation(rows)
        self.assertEqual(rows[0]['owner'],'Unassigned');self.assertEqual(rows[0]['readiness'],'unknown')
    def test_suggestions_and_confirmed_named_owners(self):
        rows,_,_=self.load('| A1 | NEXT | Fix HTML copy | HIGH | @status:open |')
        h.prepare_presentation(rows)
        self.assertEqual(rows[0]['owner'],'Coding assistant');self.assertEqual(rows[0]['owner_source'],'suggested')
        h.annotate(rows,{'UNFORGET.md::A1':{'owner':'Release team','owner_kind':'team','owner_source':'explicit','owner_basis':'User assigned the release team.'}})
        h.prepare_presentation(rows)
        self.assertEqual(rows[0]['owner'],'Release team');self.assertEqual(rows[0]['owner_source'],'explicit')
    def test_changing_recorded_owner_cannot_inherit_confirmation(self):
        header=HEADER.replace('Status |','Status | Owner |').replace('|---|---|---|---|---|','|---|---|---|---|---|---|')
        rows,_,_=self.load('| A1 | NEXT | Fix HTML copy | HIGH | @status:open | Robin |',header)
        h.annotate(rows,{'UNFORGET.md::A1':{'owner':'Alex'}})
        self.assertEqual(rows[0]['owner_source'],'suggested')
    def test_last_checked_requires_actual_evidence_and_is_not_generated(self):
        rows,_,_=self.load('| A1 | NEXT | fix | HIGH | @status:open |')
        with self.assertRaises(ValueError):h.annotate(rows,{'UNFORGET.md::A1':{'last_checked':'2026-10-07'}})
        with self.assertRaises(ValueError):h.annotate(rows,{'UNFORGET.md::A1':{'last_checked':'2026-02-30','check_basis':'Checked'}})
        h.prepare_presentation(rows)
        self.assertEqual(rows[0]['last_checked'],'')
    def test_reconciliation_and_dependencies_prevent_ready(self):
        rows,_,_=self.load('| A1 | THIS | Fix | HIGH | @status:open |')
        h.annotate(rows,{'UNFORGET.md::A1':{'readiness':'ready','readiness_basis':'Reviewed','reconciliation':'Source conflicts with current files.'}})
        h.prepare_presentation(rows)
        self.assertNotEqual(rows[0]['readiness'],'ready');self.assertTrue(rows[0]['blocker']);self.assertEqual(rows[0]['status'],'open')
        rows[0]['reconciliation']='';rows[0]['dependencies']='Account access';rows[0]['readiness']='ready'
        h.prepare_presentation(rows);self.assertEqual(rows[0]['readiness'],'waiting')
    def test_annotations_cannot_dismiss_canonical_verification(self):
        rows,_,_=self.load('| A1 | THIS | Fix | HIGH | @status:done-unverified |')
        h.annotate(rows,{'UNFORGET.md::A1':{'verification_owed':False,'readiness':'ready','readiness_basis':'Code compiles'}})
        h.prepare_presentation(rows)
        self.assertTrue(rows[0]['verification_owed']);self.assertNotEqual(rows[0]['readiness'],'ready');self.assertTrue(rows[0]['blocker'])
    def test_details_and_annotation_html_are_escaped(self):
        rows,source,_=self.load('| A1 | NEXT | Fix | HIGH | @status:open |\n\n### Detail\n- **A1** - <img src=x onerror=alert(1)> evidence\n\n- **A2** - unrelated evidence')
        h.annotate(rows,{'UNFORGET.md::A1':{'owner':'<script>bad</script>','reconciliation':'<svg onload=bad()>','last_checked':'2026-10-07','check_basis':'Read file'}})
        h.prepare_presentation(rows);out=h.render(h.select(rows,self.args()),[source],[],self.args(),0)
        self.assertNotIn('<script>bad</script>',out);self.assertNotIn('<img src=x',out);self.assertIn('&lt;img',out)
        self.assertIn('onerror=alert(1)',rows[0]['detail']);self.assertNotIn('unrelated evidence',rows[0]['detail'])
    def test_registry_is_scoped_and_readme_beats_cache(self):
        (self.path.parent/'README.md').write_text('<!-- unforget-registry:begin -->\n**Global**\n| key | value |\n|---|---|\n| report_user_name | Sam |\n| report_user_label | name |\n**Ledgers**\n<!-- unforget-registry:end -->')
        (self.path.parent/'.unforget.json').write_text('{"global":{"report_user_name":"Wrong person"}}')
        self.assertEqual(h.project_settings(self.path.parent)['user_name'],'Sam')
    def test_named_assignee_requires_name_and_confirmed_provenance_requires_basis(self):
        rows,_,_=self.load('| A1 | NEXT | Fix | HIGH | @status:open |')
        with self.assertRaises(ValueError):h.annotate(rows,{'UNFORGET.md::A1':{'owner_kind':'person'}})
        with self.assertRaises(ValueError):h.annotate(rows,{'UNFORGET.md::A1':{'owner':'Alex','owner_source':'explicit'}})


    def test_invalid_closure_cannot_be_presented_as_ready(self):
        rows,_,_=self.load('| A1 | THIS | Fix | HIGH | @status:done-verified |')
        h.annotate(rows,{'UNFORGET.md::A1':{'readiness':'ready','readiness_basis':'Implementation reviewed'}})
        h.prepare_presentation(rows)
        self.assertFalse(rows[0]['completed'])
        self.assertTrue(rows[0]['blocker'])
        self.assertNotEqual(rows[0]['readiness'],'ready')

    def test_gallery_source_link_resolves_beside_report(self):
        rows,source,_=self.load('| A1 | NEXT | Fix | HIGH | @status:open |')
        rows[0]['source']='examples/UNFORGET.md'
        rows[0]['source_link']='UNFORGET.md'
        h.prepare_presentation(rows)
        out=h.render(h.select(rows,self.args()),[source],[],self.args(),0)
        self.assertIn('href="UNFORGET.md"',out)
        self.assertNotIn('href="examples/UNFORGET.md"',out)


RATED=('<!-- unforget-format: v2 -->\n## Audit\n'
       '| # | Target | Finding | Urgency | Risk: Fix | Risk: No Fix | ROI | Blast Radius | Fix Effort | Status |\n'
       '|---|---|---|---|---|---|---|---|---|---|\n')


class SeparatorTests(LedgerHelpers, unittest.TestCase):
    """F-U1: a table's |---| line is not a row, so it never reads as an unread row."""
    def test_separator_lines_are_not_unread_rows(self):
        text=('| A1 | NEXT | one | LOW | @status:open |\n\n## Later\n| # | Target | Finding | Urgency | Status |\n'
              '| :--- | --- | ---: | :---: | --- |\n| A2 | NEXT | two | LOW | @status:open |')
        rows,_,warnings=self.load(text)
        self.assertEqual([r['id'] for r in rows],['A1','A2'])
        self.assertFalse([w for w in warnings if 'was not read' in w],warnings)
    def test_a_real_unreadable_row_is_still_reported(self):
        _,_,warnings=self.load('| _none yet_ | | | | |\n| A1 | NEXT | one | LOW | @status:open |')
        unread=[w for w in warnings if 'was not read' in w]
        self.assertEqual(len(unread),1);self.assertIn('_none yet_',unread[0])


class AnnotationCheckTests(LedgerHelpers, unittest.TestCase):
    """Item 1: an annotation's checkable claims flag themselves when the ledger or disk disagrees."""
    TODAY=h.dt.date(2026,12,5)
    def checked(self,rows_text,note,stale_after=3):
        rows,_,_=self.load(rows_text)
        h.annotate(rows,{'UNFORGET.md::A1':note})
        result=h.check_annotations(rows,self.tmp.name,stale_after,self.TODAY)
        h.prepare_presentation(rows)
        return rows[0],result
    def test_claimed_status_mismatch_flags_without_changing_status(self):
        row,(checked,flagged)=self.checked('| A1 | THIS | Fix | HIGH | @status:done-verified @verified:device |',{'claimed_status':'in-progress'})
        self.assertEqual((checked,flagged),(1,1))
        self.assertEqual(row['reconciliation'],'annotation says in-progress; ledger says @status:done-verified')
        self.assertEqual(row['status'],'done-verified');self.assertEqual(row['readiness'],'unknown')
    def test_matching_claims_do_not_flag(self):
        (Path(self.tmp.name)/'note.md').write_text('evidence')
        row,(checked,flagged)=self.checked('| A1 | THIS | Fix | HIGH | @status:open |',
            {'claimed_status':'open','evidence_path':['note.md'],'as_of':'2026-12-03'})
        self.assertEqual((checked,flagged),(3,0));self.assertEqual(row['reconciliation'],'')
    def test_missing_evidence_and_stale_as_of_both_listed(self):
        row,(checked,flagged)=self.checked('| A1 | THIS | Fix | HIGH | @status:open |',
            {'evidence_path':'READY-gone.md','as_of':'2026-12-01','reconciliation':'Owner disputes scope.'})
        self.assertEqual((checked,flagged),(2,1))
        self.assertEqual(row['reconciliation'],'Owner disputes scope.; evidence not found: READY-gone.md; '
                         'annotation as_of 2026-12-01 is 4 days old (limit 3)')
        self.assertTrue(row['blocker'])
    def test_stale_after_is_the_limit(self):
        _,(_,flagged)=self.checked('| A1 | THIS | Fix | HIGH | @status:open |',{'as_of':'2026-12-01'},stale_after=4)
        self.assertEqual(flagged,0)
    def test_bad_claims_are_rejected(self):
        rows,_,_=self.load('| A1 | THIS | Fix | HIGH | @status:open |')
        for note in ({'claimed_status':'done'},{'as_of':'12/01/2026'},{'evidence_path':3}):
            with self.assertRaises(ValueError):h.annotate(rows,{'UNFORGET.md::A1':note})
    def test_command_line_reports_the_checks(self):
        import json,subprocess,sys
        self.path.write_text(HEADER+'| A1 | THIS | Fix | HIGH | @status:done-verified @verified:device |\n| A2 | NEXT | Two | LOW | @status:open |')
        notes=Path(self.tmp.name)/'notes.json'
        notes.write_text(json.dumps({'UNFORGET.md::A1':{'claimed_status':'open'},'UNFORGET.md::A2':{'claimed_status':'open'}}))
        out=Path(self.tmp.name)/'r.html'
        run=subprocess.run([sys.executable,str(SCRIPT),'--file',str(self.path),'--output',str(out),'--view','all',
                            '--annotations',str(notes)],capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stderr)
        self.assertEqual(json.loads(run.stdout)['annotation_checks'],{'checked':2,'flagged':1})
        page=out.read_text()
        self.assertIn('data-reconciliation="true"',page);self.assertIn('2 claim(s) checked',page)


class RatingColumnTests(LedgerHelpers, unittest.TestCase):
    """Item 3: Blast Radius, Risk: Fix and Risk: No Fix as report columns."""
    def test_readings(self):
        self.assertEqual(h.risk_reading('🟢 **Low** — one view')[:2],('low','one view'))
        self.assertEqual(h.risk_reading('Medium-High: sync engine')[:2],('medium','sync engine'))
        self.assertEqual(h.risk_reading('🟡 Flat, low-affordance UI')[0],'medium')       # the word must open the cell
        self.assertIn("color dot",h.risk_reading('🟡 Flat, low-affordance UI')[1])
        self.assertEqual(h.risk_reading('Flat, low-affordance UI')[0],'')
        self.assertEqual(h.risk_reading('—')[2],h.NOT_RECORDED_SORT)
        self.assertEqual(h.blast_reading('2-5 (sync engine)')[:2],('2-5 files','sync engine'))
        self.assertEqual(h.blast_reading('🟢 1')[0],'1 file')
        self.assertEqual(h.blast_reading('~13 new files')[0],'~13 new files')       # approximate stays approximate
        self.assertEqual(h.risk_reading('🟡 Medium (zone migration) — re-scope')[1],'(zone migration) — re-scope')
    def test_columns_render_and_sort(self):
        rows,source,_=self.load('| A1 | NEXT | one | LOW | 🟢 Low | 🔴 **High** — data loss | Good | 2-5 | Sml | @status:open |\n'
                                '| A2 | NEXT | two | LOW | 🟡 Medium | 🟢 Cosmetic | Fair | 12 files | Med | @status:open |',RATED)
        args=self.args('--columns','id,finding,blast,risk_fix,risk_no_fix','--sort','risk_no_fix')
        h.prepare_presentation(rows);selected=h.select(rows,args)
        self.assertEqual([r['id'] for r in selected],['A1','A2'])
        out=h.render(selected,[source],[],args,0)
        for text in ('Blast radius','Risk: Fix','Risk: No Fix','2-5 files','data loss','dot-blue" aria-hidden="true"></span>High<'):
            self.assertTrue(text in out,text)
        self.assertEqual([r['id'] for r in h.select(rows,self.args('--sort','blast'))],['A1','A2'])
    def test_missing_columns_read_not_recorded(self):
        rows,source,_=self.load('| A1 | NEXT | one | LOW | @status:open |')
        args=self.args('--columns','id,finding,risk_fix');h.prepare_presentation(rows)
        self.assertIn('>Not recorded<',h.render(h.select(rows,args),[source],[],args,0))


class CircleMarkerTests(LedgerHelpers, unittest.TestCase):
    """Terry, 12/05/2026: every level is one page-drawn circle plus its word, in red, blue, yellow
    or white; never green or orange, no triangles or diamonds, and no emoji dots in shown cells."""
    def test_likelihood_palette(self):
        for level,color in (('certain','red'),('probable','red'),('likely','blue'),('unlikely','yellow'),
                            ('rare','white'),('improbable','white')):
            label=h.likelihood_label(level,'measured')
            self.assertIn(f'dot-{color}',label,level);self.assertIn(level.title()+' (measured)',label)
        self.assertNotIn('dot',h.likelihood_label('uncertain',None))   # uncertain: the word only
        self.assertEqual(h.likelihood_label('',None),'Not rated')
    def test_onestar_band_dots_become_circles(self):
        self.assertIn('dot-white',h.onestar_label('`risk‹★─›clear`<br>🟢 Clear'))   # green Clear reads as the lowest level
        self.assertIn('dot-yellow',h.onestar_label('🟡 Watch (mid)'))
        self.assertNotIn('dot',h.onestar_label('⚪ n/a'))
        for cell in ('🟢 Clear','🟡 Watch (mid)','🔴 Risk (high)'):self.assertNotIn(cell[0],h.onestar_label(cell))
    def test_rendered_page_has_no_dots_shapes_or_green(self):
        import re
        rows,source,_=self.load('| A1 | NEXT | one | LOW | 🔴 High | 🟢 Low | Good | 2 | Sml | @status:open @likelihood:rare @basis:reviewed |',RATED)
        args=self.args('--columns','id,finding,urgency,likelihood,risk_fix,risk_no_fix')
        h.prepare_presentation(rows);out=h.render(h.select(rows,args),[source],[],args,0)
        # Visible cells only: the expandable source details keep the ledger's raw cells by design.
        shown=''.join(re.sub(r'<details>.*?</details>','',c,flags=re.S) for c in re.findall(r'<td[^>]*>(.*?)</td>',out,re.S))
        self.assertIn('Rare (reviewed)',shown);self.assertIn('dot-blue',shown);self.assertIn('dot-white',shown)
        for mark in ('🔴','🟢','🟡','🟠','⚪','▲','◆','▽','mark-'):self.assertNotIn(mark,shown,mark)
        css=re.search(r'<style>(.*?)</style>',out,re.S)[1].lower()
        for word in ('green','orange','amber'):self.assertNotIn(word,css,word)
    def test_marker_style_is_retired_but_accepted(self):
        readme=lambda v:(self.path.parent/'README.md').write_text('<!-- unforget-registry:begin -->\n**Global**\n| key | value |\n|---|---|\n'
                                                                 f'| report_marker_style | {v} |\n**Ledgers**\n<!-- unforget-registry:end -->')
        for v in ('shapes','emoji','stars'):
            readme(v);self.assertEqual(h.project_settings(self.path.parent)['marker_style'],'circles' if v=='stars' else v)
        rows,source,_=self.load('| A1 | NEXT | one | HIGH | @status:open |')
        args=self.args('--columns','id,finding,urgency','--marker-style','shapes');h.prepare_presentation(rows)
        self.assertIn('dot-blue',h.render(h.select(rows,args),[source],[],args,0))


class PictographTests(LedgerHelpers, unittest.TestCase):
    """Shown titles and cells keep only 🛑, ⚠ and ✅ (Terry, 12/05/2026). Flags and skin tones are not in
    Unicode's pictographic class, so they are tested on their own, with the joiners left behind."""
    def test_cases(self):
        flag='\U0001F1FA\U0001F1F8'; arm='\U0001F4AA\U0001F3FD'; family='\U0001F468\u200d\U0001F469\u200d\U0001F467'
        cases=[('Ship it \U0001F6A2 now','Ship it now'),(f'Made in {flag} today','Made in today'),
               (f'Strong {arm} arm','Strong arm'),(f'Family {family} sync','Family sync'),
               ('Fog \U0001F32B\ufe0f lifts','Fog lifts'),('\U0001F6D1 Stop here','\U0001F6D1 Stop here'),
               ('\u26a0 careful','\u26a0 careful'),('\u26a0\ufe0f careful','\u26a0\ufe0f careful'),('\u2705 done','\u2705 done'),
               ('Rated 1\u2605 risk','Rated 1\u2605 risk'),('A \u2194 B','A \u2194 B'),('A \u2194\ufe0f B','A B'),
               ('\u00a9 2026','\u00a9 2026'),('Item (\U0001F6A2) moved','Item moved'),('\U0001F7E1 HIGH','HIGH'),
               ('Key 1\ufe0f\u20e3 pressed','Key 1 pressed'),('\u25b2 up \u25bd down','up down'),('plain \u2192 text \u2713','plain \u2192 text \u2713')]
        for raw,want in cases:self.assertEqual(h.shown_text(raw),want,repr(raw))
    def test_text_without_pictographs_comes_back_exactly(self):
        # Regression (S1 via Table View A3, 12/05/2026): every empty "()" and double space was
        # rewritten, so "save()" showed as "save". Only what a removal leaves behind is tidied.
        for raw in ('call modelContext.save() first','f() and g( )','a  b  c','(  )','tabs\tstay'):
            self.assertEqual(h.shown_text(raw),raw,repr(raw))
        self.assertEqual(h.shown_text('fn() and (\U0001F6A2)'),'fn() and')
        self.assertEqual(h.shown_text('Item (\U0001F6A2 \U0001F32B\ufe0f) moved'),'Item moved')
        self.assertEqual(h.cell_text('Medium: call save() after merge'),'Medium: call save() after merge')
    def test_title_strips_but_details_keep_source(self):
        rows,source,_=self.load('| A1 | NEXT | \U0001F6A2 Ship the \U0001F1FA\U0001F1F8 build \u26a0 now | HIGH | @status:open |')
        args=self.args('--columns','id,finding');h.prepare_presentation(rows)
        out=h.render(h.select(rows,args),[source],[],args,0)
        self.assertIn('<strong>Ship the build \u26a0 now</strong>',out)
        self.assertIn('\U0001F6A2 Ship the \U0001F1FA\U0001F1F8 build',out)   # raw ledger cell under details


class PhaseTwoTests(LedgerHelpers, unittest.TestCase):
    """Likelihood read from the row's text, status/urgency markers, recommended order, Next N, progress."""
    def test_likelihood_from_text_is_a_labelled_fallback(self):
        self.assertEqual(h.likelihood_from_text('Likelihood: Rare, mine, reasoned; on iPad Likely. Next'),['rare','likely'])
        self.assertEqual(h.likelihood_from_text('Likelihood: Unlikely (Probable once shipped)'),['unlikely'])
        self.assertEqual(h.likelihood_from_text('no rating here'),[])
        # Today's rating is written first; a later, likelier level must not replace it,
        # and an "uncertain" from one rater must not be dropped for another's level.
        self.assertEqual(h.likelihood_from_text('Likelihood: Improbable today; becomes Likely once wired.'),['improbable','likely'])
        self.assertEqual(h.likelihood_from_text('Likelihood: uncertain (one rater); Improbable (another). Next'),['uncertain','improbable'])
        rows,source,_=self.load('| A1 | NEXT | one. Likelihood: Rare, mine | LOW | @status:open |\n'
                                '| A2 | NEXT | two. Likelihood: Rare | LOW | @status:open @likelihood:probable |')
        self.assertEqual(rows[0]['likelihood'],'')            # the canonical field stays token-only
        self.assertEqual(h.likelihood_of(rows[0]),('rare','text'));self.assertEqual(h.likelihood_of(rows[1]),('probable','token'))
        args=self.args('--columns','id,finding,likelihood');h.prepare_presentation(rows)
        out=h.render(h.select(rows,args),[source],[],args,0)
        self.assertTrue('from the row’s text' in out);self.assertTrue('row text says Rare' in out)
        rows,source,_=self.load('| A1 | NEXT | one. Likelihood: Improbable today; Likely once wired. | LOW | @status:open |\n'
                                '| A2 | NEXT | two. Likelihood: Unlikely | LOW | @status:open |')
        self.assertEqual(h.likelihood_of(rows[0]),('improbable','text'))
        args=self.args('--columns','id,finding,likelihood','--sort','likelihood');h.prepare_presentation(rows)
        out=h.render(h.select(rows,args),[source],[],args,0)
        self.assertIn('Improbable',out);self.assertIn('sorted by the first',out)
        cell=out[out.index('>A1<'):];cell=cell[cell.index('data-label="Likelihood"'):];cell=cell[:cell.index('</td>')]
        self.assertIn(' · Likely<small>',cell)  # later readings are words, with no second band dot
        self.assertLess(out.index('>A2<'),out.index('>A1<'))  # sorted by Improbable, not by Likely
    def test_status_and_urgency_carry_markers(self):
        rows,source,_=self.load('| A1 | NEXT | one | CRIT | @status:blocked |')
        args=self.args('--columns','id,finding,status,urgency');h.prepare_presentation(rows)
        out=h.render(h.select(rows,args),[source],[],args,0)
        self.assertTrue('class="st st-blocked"><span aria-hidden="true">⊘</span> Blocked' in out)
        self.assertTrue('dot-red" aria-hidden="true"></span>Critical' in out)
    def test_recommended_order_and_next(self):
        import json,subprocess,sys
        self.path.write_text(RATED+'| A1 | LATER | later | HIGH | Low | High | Good | 1 | Sml | @status:open |\n'
                             '| A2 | THIS | blocked | HIGH | Low | High | Good | 1 | Sml | @status:blocked |\n'
                             '| A3 | THIS | big | HIGH | Low | High | Good | 1 | Large | @status:open |\n'
                             '| A4 | THIS | small | HIGH | Low | High | Good | 1 | Small | @status:open |')
        out=Path(self.tmp.name)/'r.html'
        run=subprocess.run([sys.executable,str(SCRIPT),'--file',str(self.path),'--output',str(out),'--sort','recommended','--next','2'],capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stderr[-300:])
        page=out.read_text();import re
        order=re.findall(r'data-rank="(\d+)"[^>]*data-next="(true|false)"><td data-label="ID" data-value="(A\d)"',page)
        self.assertEqual([(i,n) for _,n,i in order],[('A4','true'),('A3','true'),('A2','false'),('A1','false')])
        self.assertTrue('Recommended order' in page and 'ready before waiting' in page and 'Next 2 to start' in page)
    def test_empty_quick_filters_say_why(self):
        rows,source,_=self.load('| A1 | NEXT | one | LOW | @status:open |')
        args=self.args('--next','3');h.prepare_presentation(rows)
        out=h.render(h.select(rows,args),[source],[],args,0)
        self.assertTrue('No row has a recorded readiness check.' in out)
        self.assertTrue('“Next 3 to start” lists rows that can start now.' in out)
        self.assertTrue('class=\\"fcount\\"' in out or 'class="fcount"' in out)
    def test_progress_counts_completed_rows_and_weights_effort(self):
        import subprocess,sys
        self.path.write_text(RATED+'| A1 | THIS | done | HIGH | Low | Low | Good | 1 | Large | @status:done-verified @verified:device |\n'
                             '| A2 | THIS | owed | HIGH | Low | Low | Good | 1 | Small | @status:done-unverified |\n'
                             '| A3 | THIS | open | HIGH | Low | Low | Good | 1 | Small | @status:open |\n'
                             '| A4 | THIS | gone | HIGH | Low | Low | Good | 1 | Large | @status:withdrawn |')
        out=Path(self.tmp.name)/'r.html'
        run=subprocess.run([sys.executable,str(SCRIPT),'--file',str(self.path),'--output',str(out),'--progress'],capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stderr[-300:])
        page=out.read_text()
        # (8 + 1/2) / 10 = 85%; the withdrawn row is not counted; the table still shows only unfinished rows.
        self.assertTrue('85% · 1 done, 1 proof owed (counted half), 1 to do, of 3 rows' in page)
        self.assertEqual(page.count('<tr data-source-order'),2)
        self.assertFalse('class="progress"' in h.render([],[],[],self.args(),0))


class TagTests(LedgerHelpers, unittest.TestCase):
    """Phase 3: a plan-order tag column; the plan's order ranks first in the recommended sort."""
    LEDGER=RATED+('| A1 | THIS | Wide. Plan: P10 | HIGH | Low | Critical | Good | 1 | Small | @status:open |\n'
                  '| A2 | THIS | Probe. Plan: P2 | LOW | Low | Low | Good | 1 | Large | @status:done-verified @verified:device |\n'
                  '| A3 | THIS | Engine. Plan: P2 | LOW | Low | Low | Good | 1 | Large | @status:open |\n'
                  '| A4 | THIS | Loose end | CRIT | Low | Critical | Good | 1 | Trivial | @status:open |')
    def build(self,*flags):
        import json,subprocess,sys
        self.path.write_text(self.LEDGER);out=Path(self.tmp.name)/'r.html'
        run=subprocess.run([sys.executable,str(SCRIPT),'--file',str(self.path),'--output',str(out),'--force',*flags],capture_output=True,text=True)
        return run,(out.read_text() if out.exists() else '')
    def ids(self,page):
        import re
        return re.findall(r'<td data-label="ID" data-value="(A\d)"',page)
    def test_plan_order_ranks_first_and_natural_order(self):
        run,page=self.build('--tag',r'Plan: (P\d+)','--sort','recommended','--columns','id,tag,finding')
        self.assertEqual(run.returncode,0,run.stderr[-300:])
        self.assertEqual(self.ids(page),['A3','A1','A4'])          # P2 before P10; untagged last
        self.assertTrue('>P10</td>' in page and '>Untagged</td>' in page and 'plan order (tag)' in page)
        self.assertTrue('<caption><b>Rows are in recommended order (plan order (tag), then release blockers first' in page)
        self.assertTrue('id="rankorder" aria-pressed="true">↕ Recommended order' in page)
    def test_tag_order_and_step_progress(self):
        run,page=self.build('--tag',r'Plan: (P\d+)','--tag-order','P10,P2','--sort','tag','--progress','--columns','id,tag,finding')
        self.assertEqual(run.returncode,0,run.stderr[-300:])
        self.assertEqual(self.ids(page),['A1','A3','A4'])
        self.assertTrue('Plan step P2</b> <span>50% · 1 done · 1 to do</span>' in page)   # one line, no zero parts
        self.assertTrue('Untagged rows' in page)
    def test_tag_needs_a_group_and_the_column_needs_tag(self):
        self.assertNotEqual(self.build('--tag','Plan: P\\d+')[0].returncode,0)
        self.assertNotEqual(self.build('--columns','id,tag,finding')[0].returncode,0)


class OtherLedgerTests(LedgerHelpers, unittest.TestCase):
    """A report names the ledgers beside its inputs that it did not read, registered or not."""
    def test_other_ledgers_are_named_with_counts(self):
        import json,subprocess,sys
        d=Path(self.tmp.name)
        (d/'README.md').write_text('<!-- unforget-registry:begin -->\n**Global**\n| key | value |\n|---|---|\n**Ledgers**\n'
            '| name | path | role | axis | discipline | parent | death |\n|---|---|---|---|---|---|---|\n'
            '| UNFORGET | UNFORGET.md | main | — | — | — | — |\n| SITE-UNFORGET | SITE-UNFORGET.md | domain-child | — | — | UNFORGET.md | — |\n'
            '| GONE-UNFORGET | GONE-UNFORGET.md | domain-child | — | — | UNFORGET.md | — |\n<!-- unforget-registry:end -->\n')
        self.path.write_text(HEADER+'| A1 | THIS | one | HIGH | @status:open |')
        (d/'SITE-UNFORGET.md').write_text(HEADER+'| S1 | THIS | site | HIGH | @status:open |\n| S2 | NEXT | done | LOW | @status:done-verified @verified:device |')
        (d/'AUDIT-UNFORGET.md').write_text(HEADER+'| U1 | NEXT | audit | LOW | @status:open |')
        out=d/'r.html'
        run=subprocess.run([sys.executable,str(SCRIPT),'--file',str(self.path),'--output',str(out)],capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stderr[-300:])
        others={Path(o['path']).name:o for o in json.loads(run.stdout)['other_ledgers']}
        self.assertEqual(set(others),{'SITE-UNFORGET.md','GONE-UNFORGET.md','AUDIT-UNFORGET.md'})
        self.assertEqual((others['SITE-UNFORGET.md']['unfinished'],others['SITE-UNFORGET.md']['blockers']),(1,1))
        self.assertFalse(others['AUDIT-UNFORGET.md']['registered'])
        self.assertIn('missing',others['GONE-UNFORGET.md']['problem'])
        page=out.read_text()
        self.assertTrue('Other ledgers in this project:</b> 3 more ledgers beside the ones read, 1 not in the registry' in page)
        run=subprocess.run([sys.executable,str(SCRIPT),'--file',str(self.path),'--file',str(d/'SITE-UNFORGET.md'),'--output',str(out),'--force'],capture_output=True,text=True)
        self.assertNotIn('SITE-UNFORGET.md',[Path(o['path']).name for o in json.loads(run.stdout)['other_ledgers']])

class AccountingTests(LedgerHelpers, unittest.TestCase):
    """ledger-thinning r2 (views only), accepted by Astra 12/05/2026 with conditions C1 and C2:
    every row read is counted once, under the first rule that excludes it; Next N never picks a
    parked row; parking fields never change search; labels say what the reveal flags do."""
    ROWS=('| A1 | NEXT | Sync redesign: tooltip | LOW | Good | Small | @status:open |\n'
          '| A2 | NEXT | Sync redesign: label | LOW | Good | Small | @status:done-verified @verified:device |\n'
          '| A3 | SOMEDAY | Sync redesign: big cleanup | LOW | Good | Large | @status:open @likelihood:rare @parked:likelihood |\n'
          '| A4 | SOMEDAY | Other: cosmetic | LOW | Good | Small | @status:open @likelihood:rare @parked:likelihood |\n'
          '| A5 | NEXT | Sync redesign: logged by a session | LOW | Good | Small | @status:open @parked |\n'
          '| A6 | NEXT | Other: blocked thing | LOW | Good | Small | @status:blocked @likelihood:improbable @parked:likelihood |\n'
          '| A7 | THIS | Sync redesign: blocker | HIGH | Good | Small | @status:open |\n'
          '| A8 | NEXT | Sync redesign: withdrawn | LOW | Good | Small | @status:withdrawn |\n')
    def acct(self,*flags):
        rows,_,_=self.load(self.ROWS,HEADER_RATED);a=self.args(*flags);shown=h.select(rows,a)
        acc=a.select_info['accounting'];self.assertEqual(acc['read'],acc['outside_scope']+acc['in_scope'],(flags,acc))
        self.assertEqual(acc['in_scope'],acc['shown']+acc['hidden_by_view']+acc['set_aside_hidden']+acc['past_limit'])
        return rows,a,shown,acc
    def test_partition_sums_for_every_combination(self):
        for flags in ((),('--view','all'),('--view','completed'),('--status','done-verified'),('--query','Sync redesign'),
                      ('--include-set-aside',),('--limit','1'),('--effort','trivial'),('--id','A3'),('--target','NEXT','--limit','1'),
                      ('--query','Sync redesign','--effort','large','--include-set-aside')):
            self.acct(*flags)
    def test_scoped_report_counts_only_its_own_set_aside_rows(self):
        _,_,_,acc=self.acct('--query','Sync redesign')
        self.assertEqual(acc['set_aside_hidden'],1)                       # A3 only; A4 and A6 are outside the search
        self.assertEqual(acc['outside_by_filter'],{'search':2})
    def test_status_replaces_the_view(self):
        _,_,shown,acc=self.acct('--status','done-verified')
        self.assertEqual([r['id'] for r in shown],['A2']);self.assertEqual(acc['hidden_by_view'],0)
        self.assertEqual(acc['outside_by_filter'].get('status'),7)
    def test_blocked_set_aside_row_stays_hidden(self):
        _,_,shown,acc=self.acct()
        self.assertNotIn('A6',[r['id'] for r in shown]);self.assertEqual(acc['set_aside_hidden'],3)
    def test_completed_view_names_unfinished_rows(self):
        rows,a,_,acc=self.acct('--view','completed')
        self.assertEqual(acc['view_hides'],'unfinished');self.assertIn('Hidden by the view: ',h.accounting_line(a,['UNFORGET.md']))
    def test_shown_rows_unchanged_by_the_reorder(self):
        # Control: the same rows as the pre-change selector for a plain unfinished report.
        _,_,shown,_=self.acct()
        self.assertEqual(sorted(r['id'] for r in shown),['A1','A5','A7'])
    def test_parked_waiting_is_a_subset_of_shown_and_never_finished(self):
        _,a,_,acc=self.acct()
        self.assertEqual(acc['parked_shown'],1)                           # A5, counted once, as shown
        self.assertIn('Shown: 3, 1 of them parked and waiting for you.',h.accounting_line(a,['UNFORGET.md']))
        rows,_,_=self.load('| B1 | NEXT | x | LOW | @status:done-verified @verified:device @parked |')
        b=self.args('--view','all');h.select(rows,b);self.assertEqual(b.select_info['accounting']['parked_shown'],0)
    def test_c2_set_aside_count_comes_before_effort(self):
        # Astra r2 C2: a Large parked row in a trivial-effort report is counted as set aside, and
        # --include-set-aside alone will not show it, so the line must say other filters still apply.
        _,a,shown,acc=self.acct('--query','Sync redesign','--effort','trivial')
        self.assertEqual(acc['set_aside_hidden'],1)
        line=h.accounting_line(a,['UNFORGET.md'])
        self.assertIn('other filters still apply',line);self.assertIn('Counted before the effort and ROI filters',line)
        _,b,shown2,_=self.acct('--query','Sync redesign','--effort','trivial','--include-set-aside')
        self.assertNotIn('A3',[r['id'] for r in shown2])
    def test_c2_finished_row_filtered_by_effort_counts_under_the_view(self):
        _,_,_,acc=self.acct('--effort','trivial')
        self.assertEqual(acc['hidden_by_view'],2)                         # A2 and A8 are finished: counted under the view,
        self.assertEqual(acc['outside_by_filter']['effort'],3)            # never by the effort filter (A1, A5, A7 are Small)
    def test_limit_never_cuts_a_blocker_and_is_counted(self):
        _,_,shown,acc=self.acct('--limit','1')
        self.assertIn('A7',[r['id'] for r in shown]);self.assertEqual(acc['shown']+acc['past_limit'],3)
    def test_next_n_never_marks_a_parked_row(self):
        rows,_,_=self.load(self.ROWS,HEADER_RATED)
        a=self.args('--include-set-aside','--view','all','--columns','id,finding');h.prepare_presentation(rows)
        out=h.render(h.select(rows,a),[],[],a,0)
        for rid,want in (('A1','true'),('A3','false'),('A5','false'),('A7','true')):
            row=re.search(rf'<tr [^>]*>(?:(?!</tr>).)*?>{rid}<',out,re.S)[0]
            self.assertIn(f'data-next="{want}"',row,rid)
        self.assertIn('blocked, waiting on verification or a dependency, or parked',out)
    def test_c1_parking_fields_do_not_change_search(self):
        rows,_,_=self.load('| T1 | NEXT | Tooltip alignment | LOW | @status:open |\n| T2 | NEXT | Another | LOW | @status:open @parked |')
        self.assertIn('parked',rows[0]);self.assertNotIn('parked',h.public(rows[0]))   # internal, not searchable
        a=self.args('--query','parked');shown=h.select(rows,a)
        self.assertEqual([r['id'] for r in shown],['T2'])                     # matches T2's own source text only
        h.prepare_presentation(rows);out=h.render(h.select(rows,self.args()),[],[],self.args(),0)
        t1=re.search(r'<tr [^>]*data-search="([^"]*)"[^>]*>(?:(?!</tr>).)*?>T1<',out,re.S)[1]
        self.assertNotIn('parked',t1)                                         # the page search projection too
    def test_c2_progress_label_names_its_differences(self):
        import json,subprocess,sys
        self.path.write_text(HEADER_RATED+self.ROWS)
        out=Path(self.tmp.name)/'p.html'
        subprocess.run([sys.executable,str(SCRIPT),'--file',str(self.path),'--output',str(out),'--progress','--limit','1',
                        '--status','open'],capture_output=True,text=True,check=True)
        page=out.read_text()
        self.assertIn('the bar counts every row this report',page);self.assertIn('before --status and --limit',page)
        self.assertIn('leaves out withdrawn rows',page)
    # Astra, ledger-thinning-build r1, C2: her saved fixture, a finished Large row and an open Trivial one.
    DONE_LARGE=('| D1 | NEXT | Completed large item | LOW | Good | Large | @status:done-verified @verified:device |\n'
                '| D2 | NEXT | Open trivial item | LOW | Good | Trivial | @status:open |\n')
    def report(self,*flags):
        import json,subprocess,sys
        self.path.write_text(HEADER_RATED+self.DONE_LARGE);out=Path(self.tmp.name)/('r%d.html'%len(flags))
        if out.exists():out.unlink()
        data=json.loads(subprocess.run([sys.executable,str(SCRIPT),'--file',str(self.path),'--output',str(out),*flags],
                                       capture_output=True,text=True,check=True).stdout)
        return data,out.read_text()
    def test_c2_view_advice_is_qualified_when_a_later_filter_applies(self):
        data,_=self.report('--effort','trivial','--progress')
        line=next(w for w in data['warnings'] if w.startswith('Read'))
        self.assertIn('show them with --view all; set-aside rules, other filters and the limit still apply',line)
        revealed,_=self.report('--effort','trivial','--view','all')
        self.assertEqual(revealed['rows'],1)     # why the qualifier is needed: D1 stays out under --effort trivial
        plain,_=self.report()   # qualified even with no later flag: set-aside rules always still apply
        self.assertIn('set-aside rules, other filters and the limit still apply',next(w for w in plain['warnings'] if w.startswith('Read')))
    def test_c2_completed_view_advice_with_a_likelihood_parked_row(self):
        # Astra, ledger-thinning-build r2 (DONE-PARKED): --view all alone does not reveal an unfinished
        # likelihood-parked row, so the completed view's advice must not promise that it does.
        import json,subprocess,sys
        self.path.write_text(HEADER_RATED+'| D1 | NEXT | Done item | LOW | Good | Small | @status:done-verified @verified:device |\n'
                             '| P1 | NEXT | Parked item | LOW | Good | Small | @status:open @likelihood:rare @parked:likelihood |\n')
        def run(*flags):
            out=Path(self.tmp.name)/('dp%d.html'%len(flags))
            if out.exists():out.unlink()
            d=json.loads(subprocess.run([sys.executable,str(SCRIPT),'--file',str(self.path),'--output',str(out),*flags],
                                        capture_output=True,text=True,check=True).stdout)
            return d,next(w for w in d['warnings'] if w.startswith('Read')),re.findall(r'data-source-order[^>]*>.*?>(D1|P1)<',out.read_text(),re.S)
        d,line,ids=run('--view','completed')
        self.assertIn('Hidden by the view: 1 unfinished (show them with --view all; set-aside rules',line);self.assertEqual(ids,['D1'])
        d,line,ids=run('--view','all')
        self.assertIn('Set aside by likelihood: 1',line);self.assertEqual(ids,['D1'])      # the advice alone does not reveal P1
        d,line,ids=run('--view','all','--include-set-aside')
        self.assertEqual(sorted(ids),['D1','P1'])
    def test_c2_progress_basis_only_when_rows_differ_and_never_claims_rows_it_does_not_count(self):
        _,page=self.report('--effort','trivial','--progress')
        self.assertIn('of 1 row',page);self.assertNotIn('Its rows differ',page)       # same row as the table
        self.assertNotIn('includes the finished and set-aside rows',page)
        _,page=self.report('--view','completed','--progress')
        self.assertIn('of 2 rows',page);self.assertIn('Its rows differ from the table',page)
        self.assertNotIn('includes the finished and set-aside rows',page)
    def test_json_keeps_keys_and_adds_accounting(self):
        import json,subprocess,sys
        self.path.write_text(HEADER_RATED+self.ROWS);out=Path(self.tmp.name)/'j.html'
        data=json.loads(subprocess.run([sys.executable,str(SCRIPT),'--file',str(self.path),'--output',str(out)],
                                       capture_output=True,text=True,check=True).stdout)
        for key in ('matched','set_aside_hidden','accounting'):self.assertIn(key,data)
        self.assertEqual(data['accounting']['read'],8)


class RowsJsonContractTests(LedgerHelpers, unittest.TestCase):
    """U1 (Tablesmith, Terry 12/05/2026): --rows-json writes the report's rows as data. The keys and
    types pinned here are the contract another tool reads. Adding a key means updating ROW_KEYS
    here and reference/html-report.md "Rows as JSON"; renaming or removing one, or changing a
    value's type, also means raising ROWS_JSON_VERSION."""
    ENVELOPE=['format','version','generated','criteria','accounting','sources','warnings','extra_columns','rows']
    ROW_KEYS={'id':str,'ledger':str,'source':str,'line':int,'section':str,'finding':str,'status':str,'target':str,
              'urgency':str,'blocker':bool,'completed':bool,'set_aside':bool,'parked':bool,'parked_reason':(str,type(None)),
              'likelihood':str,'basis':str,'likelihood_text':str,'likelihood_readings':list,'onestar':str,'blast':str,
              'risk_fix':str,'risk_no_fix':str,'integrity_issues':list,'ux':str,'ux_basis':str,'owner':str,'next':str,
              'effort':str,'roi':str,'original':dict,'notes':list,'detail':str,'owner_kind':str,'owner_source':str,
              'owner_basis':str,'verification':str,'verification_owed':bool,'last_checked':str,'check_basis':str,
              'dependencies':str,'reconciliation':str,'readiness':str,'readiness_basis':str,'rank':int,'extra':dict}
    LEDGER=('| A1 | THIS | Fix the save | HIGH | @status:open |\n'
            '| A2 | NEXT | Sync redesign step | LOW | @status:in-progress |\n'
            '| A3 | NEXT | Old work | LOW | @status:done-verified @verified:device |\n'
            '| A4 | LATER | Waiting for you | MEDIUM | @status:open @parked |\n'
            '| A5 | LATER | Unlikely edge | LOW | @status:open @likelihood:rare @parked:likelihood |')
    def run_report(self,*flags,rows_json='rows.json',ok=True):
        import json,subprocess,sys
        if not self.path.exists():self.path.write_text(HEADER+self.LEDGER)
        out=Path(self.tmp.name)/'r.html';target=Path(self.tmp.name)/rows_json
        run=subprocess.run([sys.executable,str(SCRIPT),'--file',str(self.path),'--output',str(out),'--force',
                            '--rows-json',str(target),*flags],capture_output=True,text=True)
        if not ok:return run,target
        self.assertEqual(run.returncode,0,run.stderr)
        return json.loads(run.stdout),json.loads(target.read_text(encoding='utf-8')),out.read_text(encoding='utf-8')
    def test_envelope_and_row_keys_are_the_contract(self):
        stdout,doc,_=self.run_report('--view','all','--include-set-aside')
        self.assertEqual(list(doc),self.ENVELOPE)
        self.assertEqual((doc['format'],doc['version']),('unforget-rows',1))
        h.dt.datetime.fromisoformat(doc['generated'])
        self.assertEqual(len(doc['rows']),5)
        for row in doc['rows']:
            self.assertEqual(set(row),set(self.ROW_KEYS),row['id'])
            for key,kind in self.ROW_KEYS.items():self.assertIsInstance(row[key],kind,f"{row['id']}.{key}")
        self.assertEqual(stdout['rows_json'],str((Path(self.tmp.name)/'rows.json').resolve()))
    def test_rows_are_the_tables_rows_in_report_order(self):
        import re
        for flags in (['--sort','urgency'],['--view','all','--sort','id','--limit','2'],['--query','sync']):
            _,doc,page=self.run_report(*flags)
            table=re.findall(r'<td data-label="ID" data-value="([^"]+)"',page)
            self.assertTrue(table,flags)
            self.assertEqual([r['id'] for r in doc['rows']],table,flags)
            self.assertEqual([r['rank'] for r in doc['rows']],list(range(1,len(table)+1)))
    def test_selection_annotations_and_accounting_carried(self):
        import json
        notes=Path(self.tmp.name)/'notes.json'
        notes.write_text(json.dumps({'UNFORGET.md::A1':{'title':'Save fix','ux':'severe','ux_basis':'Data loss.'}}))
        stdout,doc,_=self.run_report('--target','THIS','--annotations',str(notes))
        self.assertEqual([r['id'] for r in doc['rows']],['A1'])
        self.assertEqual((doc['rows'][0]['title'],doc['rows'][0]['ux']),('Save fix','severe'))
        self.assertEqual(doc['accounting'],stdout['accounting'])
        self.assertEqual(doc['criteria']['target'],['THIS'])
        self.assertEqual(doc['sources'][0]['ledger'],'UNFORGET.md')
    def test_parking_state_is_data_but_internal_keys_stay_out(self):
        _,doc,_=self.run_report('--view','all','--include-set-aside')
        rows={r['id']:r for r in doc['rows']}
        self.assertEqual((rows['A4']['parked'],rows['A4']['parked_reason']),(True,None))
        self.assertEqual((rows['A5']['parked'],rows['A5']['parked_reason'],rows['A5']['set_aside']),(True,'likelihood',True))
        self.assertEqual((rows['A1']['parked'],rows['A1']['parked_reason']),(False,None))
        for row in doc['rows']:self.assertNotIn('vocab_key',row)
        _,default,_=self.run_report()   # the default view still sets A5 aside: it is not in the rows
        self.assertNotIn('A5',[r['id'] for r in default['rows']])
    def test_refusals_leave_existing_files_alone(self):
        import json,subprocess,sys
        run,_=self.run_report(rows_json='rows.txt',ok=False)
        self.assertNotEqual(run.returncode,0);self.assertIn('.json',run.stderr)
        notes=Path(self.tmp.name)/'notes.json';notes.write_text('{}')
        run,_=self.run_report('--annotations',str(notes),rows_json='notes.json',ok=False)
        self.assertNotEqual(run.returncode,0);self.assertEqual(notes.read_text(),'{}')
        kept=Path(self.tmp.name)/'kept.json';kept.write_text('old')
        out=Path(self.tmp.name)/'fresh.html'
        run=subprocess.run([sys.executable,str(SCRIPT),'--file',str(self.path),'--output',str(out),'--rows-json',str(kept)],
                           capture_output=True,text=True)
        self.assertNotEqual(run.returncode,0);self.assertEqual(kept.read_text(),'old');self.assertFalse(out.exists())
    def test_without_the_option_nothing_extra_is_written(self):
        import json,subprocess,sys
        self.path.write_text(HEADER+self.LEDGER)
        out=Path(self.tmp.name)/'r.html'
        run=subprocess.run([sys.executable,str(SCRIPT),'--file',str(self.path),'--output',str(out)],capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stderr)
        self.assertIsNone(json.loads(run.stdout)['rows_json'])
        self.assertEqual(sorted(p.name for p in Path(self.tmp.name).iterdir()),['UNFORGET.md','r.html'])


class ExtraColumnTests(LedgerHelpers, unittest.TestCase):
    """U2 (Tablesmith, Terry 12/05/2026): an annotation's extra object holds user-added columns.
    Page-only: a name that matches a ledger field is refused, so an added column can never act as
    a second ledger, and no extra value changes status, target, blocker or selection."""
    LEDGER=('| A1 | THIS | Fix the save | HIGH | @status:open |\n'
            '| A2 | NEXT | Sync step | LOW | @status:open |\n'
            '| A3 | NEXT | Other step | MEDIUM | @status:open |')
    NOTES={'UNFORGET.md::A2':{'extra':{'Reviewed':True,'Score':3,'Due':'2026-12-20'}},
           'UNFORGET.md::A1':{'extra':{'Reviewed':False,'Comment':'approved by QA'}}}
    def note(self,extra,key='UNFORGET.md::A1'):
        rows,_,_=self.load(self.LEDGER)
        return h.annotate(rows,{key:{'extra':extra}}),rows
    def build(self,*flags,notes=None):
        import json,subprocess,sys
        self.path.write_text(HEADER+self.LEDGER)
        path=Path(self.tmp.name)/'notes.json';path.write_text(json.dumps(self.NOTES if notes is None else notes))
        out=Path(self.tmp.name)/'r.html';rj=Path(self.tmp.name)/'rows.json'
        run=subprocess.run([sys.executable,str(SCRIPT),'--file',str(self.path),'--output',str(out),'--rows-json',str(rj),
                            '--force','--annotations',str(path),*flags],capture_output=True,text=True)
        return run,out,rj
    def test_added_columns_follow_the_chosen_ones_in_annotation_order(self):
        import json,re
        run,out,rj=self.build()
        self.assertEqual(run.returncode,0,run.stderr)
        page=out.read_text()
        heads=re.findall(r'<button data-col="\d+">([^<]+) ↕</button>',page)
        self.assertEqual(heads[-4:],['Reviewed','Score','Due','Comment'])
        self.assertEqual(heads[:-4],[h.COLUMN_LABELS.get(c,c.title()) for c in h.DEFAULT_COLUMNS])
        self.assertIn('<td data-label="Reviewed" data-value="1">Yes</td>',page)
        self.assertIn('<td data-label="Reviewed" data-value="0">No</td>',page)
        self.assertIn('<td data-label="Score" data-value="3">3</td>',page)
        self.assertIn('<td data-label="Due" data-value="2026-12-20">2026-12-20</td>',page)
        self.assertIn('<td data-label="Score" data-value=""></td>',page)   # A1 and A3 have no score
        self.assertIn('never written to the ledger: Reviewed, Score, Due, Comment.',page)
        doc=json.loads(rj.read_text())
        self.assertEqual(doc['extra_columns'],['Reviewed','Score','Due','Comment'])
        extra={r['id']:r['extra'] for r in doc['rows']}
        self.assertEqual(extra,{'A1':{'Reviewed':False,'Comment':'approved by QA'},
                                'A2':{'Reviewed':True,'Score':3,'Due':'2026-12-20'},'A3':{}})
    def test_names_of_ledger_fields_are_refused(self):
        header=HEADER.replace('Status |','Status | Area |').replace('|---|---|---|---|---|','|---|---|---|---|---|---|')
        for name in ('Status','status','STATUS','Fix effort','fix_effort','FIX-EFFORT','Risk: No Fix','Likelihood',
                     'Target','Urgency','Release gate','1-Star Risk','Done','Verified','Priority','Parked','Extra','Area','#'):
            rows,_,_=self.load('| A1 | THIS | Fix | HIGH | @status:open | x |',header)
            with self.assertRaises(ValueError,msg=name):h.annotate(rows,{'UNFORGET.md::A1':{'extra':{name:'x'}}})
    def test_bad_names_and_values_are_refused(self):
        for extra in ({' Reviewed':True},{'':1},{'Reviewed':None},{'Reviewed':[1]},{'Reviewed':{'a':1}},
                      {'Reviewed':float('nan')},{'Reviewed':float('inf')}):
            with self.assertRaises(ValueError,msg=repr(extra)):self.note(extra)
        with self.assertRaises(ValueError):self.note(['Reviewed'])
        rows,_,_=self.load(self.LEDGER)
        with self.assertRaises(ValueError):   # one column, one spelling
            h.annotate(rows,{'UNFORGET.md::A1':{'extra':{'Reviewed':True}},'UNFORGET.md::A2':{'extra':{'reviewed':True}}})
    def test_extra_never_changes_the_ledger_reading(self):
        plain_rows,_,_=self.load(self.LEDGER)
        columns,rows=self.note({'Reviewed':True,'Sprint':'done'})
        self.assertEqual(columns,['Reviewed','Sprint'])
        for a,b in zip(plain_rows,rows):
            for key in ('status','target','blocker','completed','urgency','set_aside'):self.assertEqual(a[key],b[key])
        self.assertEqual([r['id'] for r in h.select(rows,self.args())],[r['id'] for r in h.select(plain_rows,self.args())])
    def test_search_reads_values_not_the_field_name(self):
        import json
        run,_,rj=self.build('--query','approved')
        self.assertEqual(run.returncode,0,run.stderr)
        self.assertEqual([r['id'] for r in json.loads(rj.read_text())['rows']],['A1'])
        run,_,rj=self.build('--query','extra')
        self.assertEqual(json.loads(rj.read_text())['rows'],[])
        _,out,_=self.build()
        self.assertNotIn(' extra ',' '.join(__import__('re').findall(r'data-search="([^"]*)"',out.read_text())))
    def test_refused_annotation_stops_the_build(self):
        run,out,rj=self.build(notes={'UNFORGET.md::A1':{'extra':{'Status':'done'}}})
        self.assertNotEqual(run.returncode,0);self.assertIn('names a ledger field',run.stderr)
        self.assertFalse(out.exists());self.assertFalse(rj.exists())
    def test_tag_label_and_added_column_cannot_share_a_name(self):
        run,_,_=self.build('--tag','(Sync)','--tag-label','Reviewed')
        self.assertNotEqual(run.returncode,0);self.assertIn('tag column',run.stderr)
    def test_without_extra_nothing_changes(self):
        import json
        run,out,rj=self.build(notes={'UNFORGET.md::A1':{'title':'Save fix'}})
        self.assertEqual(run.returncode,0,run.stderr)
        self.assertNotIn('class="added"',out.read_text())
        doc=json.loads(rj.read_text());self.assertEqual(doc['extra_columns'],[])
        self.assertTrue(all(r['extra']=={} for r in doc['rows']))


if __name__=='__main__':unittest.main()
