"""Regression tests for guided atlas decade routes and browser year filtering."""

import ast
from pathlib import Path
import shutil
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]


class DashboardDecadeTest(unittest.TestCase):
    def test_checked_in_search_matches_the_generator(self):
        tree = ast.parse((ROOT / "indology_archive_research/search.py").read_text(encoding="utf-8"))
        writer = next(item for item in tree.body
                      if isinstance(item, ast.FunctionDef) and item.name == "write_search_html")
        template = next(item.value for item in writer.body
                        if isinstance(item, ast.Assign)
                        and any(isinstance(target, ast.Name) and target.id == "html"
                                for target in item.targets))
        self.assertTrue((ROOT / "dashboard/search.html").read_bytes()
                        == ast.literal_eval(template).encode("utf-8"),
                        "checked-in search HTML differs from its generator")

    def test_guided_decade_links_use_the_year_filter(self):
        html = (ROOT / "dashboard/index.html").read_text(encoding="utf-8")
        for year in (1990, 2000, 2010, 2020):
            self.assertTrue(f'search.html?kind=threads&amp;year={year}s">{year}s</a>' in html,
                            f"missing year filter for {year}s")
            self.assertFalse(f'search.html?kind=threads&amp;q={year // 10}">{year}s</a>' in html,
                             f"legacy free-text link for {year}s")

    @unittest.skipUnless(shutil.which("node"), "Node is needed to run the browser filter logic")
    def test_decade_matches_years_not_unrelated_numbers(self):
        html = (ROOT / "dashboard/search.html").read_text(encoding="utf-8")
        script = html.split("<script>", 1)[1].split("</script>", 1)[0]
        result = subprocess.run(
            ["node", "-e", HARNESS], input=script, capture_output=True,
            text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


HARNESS = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
const source = require('node:fs').readFileSync(0, 'utf8');
const sample = [
  {subject: 'Fixture: reference 202', year: '2000'},
  {subject: 'Fixture: grammar', year: '2020'},
  {subject: 'Fixture: philology', year: '2029'},
  {subject: 'Fixture: catalog index 202', year: '2030'},
  {subject: 'Fixture: undated 202'}
];
function widget(value, options) {
  return {
    get value() { return value; },
    set value(next) { value = !options || options.includes(next) ? next : ''; },
    appendChild(option) { if (options) options.push(option.value); },
    addEventListener() {}
  };
}
async function run(search) {
  const els = {
    q: widget(''), kind: widget('threads', ['threads', 'authors', 'topics', 'messages']),
    topic: widget('', ['']), func: widget('', ['']), year: widget('', ['']),
    browse: widget(''), summary: {}, results: {}
  };
  const context = vm.createContext({
    document: {getElementById: id => els[id], createElement: () => ({}), addEventListener() {}},
    window: {location: {search}}, URLSearchParams,
    fetch: async url => ({json: async () => url.includes('search_threads.json') ? sample : []})
  });
  await vm.runInContext(source, context);
  return {selected: els.year.value, q: els.q.value, summary: els.summary.textContent,
    subjects: JSON.parse(vm.runInContext('JSON.stringify(filterRows("threads").map(row => row.subject))', context))};
}
(async () => {
  const decade = await run('?kind=threads&year=2020s');
  assert.deepEqual(decade, {selected:'2020s', q:'', summary:'2 shown, 2 matched.',
    subjects:['Fixture: grammar','Fixture: philology']});
  const emptyDecade = await run('?kind=threads&year=2040s');
  assert.deepEqual(emptyDecade, {selected:'2040s', q:'', summary:'0 shown, 0 matched.', subjects:[]});
  const unfiltered = await run('?kind=threads');
  for (const value of ['2041s', '2040s%0A', '2040']) {
    assert.deepEqual(await run(`?kind=threads&year=${value}`), unfiltered);
  }
  assert.deepEqual((await run('?kind=threads&year=2020')).subjects, ['Fixture: grammar']);
  assert.deepEqual((await run('?kind=threads&year=2020s&q=grammar')).subjects, ['Fixture: grammar']);
  assert.ok((await run('?kind=threads&q=202')).subjects.includes('Fixture: reference 202'));
})().catch(error => { console.error(error); process.exitCode = 1; });
"""


if __name__ == "__main__":
    unittest.main()
