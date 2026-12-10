"""chromokit's copier template (copier.yml, template/), rendered and applied.

    uv run --no-project --with pytest --with pyyaml pytest test/template

- **Rendered** with the answers of each Python repository of the project
  (test/fixtures/template/answers, each the repository's own), and once more
  with the optional jobs (CI's MultiQC step, an integration job in a conda
  environment): actionlint and zizmor pass on the workflows, every TOML and
  YAML file parses, CITATION.cff validates, the rendered tests/test_docs.py
  passes ruff at the repository's line length (and stays formatted at every
  length from 79 to 130), nothing of the template's own syntax is left, and
  Dependabot keeps the floors. The auto-merge step runs against the rules
  API's answers: it merges only where a ruleset requires checks. The MultiQC
  step runs on the report kit's files, and fails on a sample without a row.
- **Applied** to three sample packages (test/fixtures/template/samples) as a
  repository applies it: the template, chromokit's docs and report kits, the
  package's own dependencies; then what its CI runs: `uv lock`, the tests,
  ruff, ty, the check of pre-commit's ruff, pre-commit, the docs' build and
  `chromokit check`, bump-my-version's dry run, a release candidate then its
  release, the build and twine, and the install job's own scripts.

Every tool runs through uvx or uv, at a pinned version, and node runs
chromokit's command line. The template is rendered from the working tree
(--vcs-ref HEAD).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "test" / "fixtures" / "template"
ANSWERS = sorted((FIXTURES / "answers").glob("*.yml"))
SAMPLES = sorted(path.name for path in (FIXTURES / "samples").iterdir())

COPIER = "copier==9.19.1"
ACTIONLINT = "actionlint-py==1.7.12.25"
#: The shellcheck actionlint runs on every script: without one on PATH, it
#: skips them silently (GitHub's runners have one, a container may not).
SHELLCHECK = "shellcheck-py==0.11.0.1"
ZIZMOR = "zizmor==1.33.1"
RUFF = "ruff==0.17.4"
CFFCONVERT = "cffconvert==2.0.0"
TWINE = "twine==7.0.0"
#: The conventions' lint rules (CONVENTIONS.md § 5).
RULES = ["--select", "E,W,F,I,B,UP,SIM,RUF", "--ignore", "E501"]
#: Each sample's own dependencies, which a repository writes itself.
DEPENDENCIES = {"click": ["click>=8.1"], "scripts": ["click>=8.1"], "docopt": ["docopt-ng>=0.9"]}
MULTIQC = "multiqc==1.35"  # the version CONVENTIONS.md § 12 checks against
#: The optional jobs, which no repository's answers have yet, rendered on
#: hicstuff's answers: CI's MultiQC step, and an integration job in a conda
#: environment.
OPTIONAL = {
    "multiqc_run": 'cp "$RUNS"/*.report_mqc.yaml "$REPORTS"/\n',
    "multiqc_samples": ["S1", "S2"],
    "conda_env": "env/conda-lock.yml",
    "conda_run": "in_env bash tests/build_indexes.sh 4\nin_env python -m pytest tests/test_integration.py --no-cov\n",
}
RENDERS = [*(path.stem for path in ANSWERS), "hicstuff-optional"]

pytestmark = pytest.mark.skipif(
    shutil.which("uv") is None or shutil.which("node") is None, reason="needs uv and node"
)


def run(*args, cwd=None, env=None, check=True):
    """A command, its output kept; a failure shows it."""
    result = subprocess.run(
        [str(arg) for arg in args], cwd=cwd, env=env, capture_output=True, text=True, check=False
    )
    if check and result.returncode != 0:
        pytest.fail(f"{' '.join(map(str, args))} exited {result.returncode}:\n{result.stdout}\n{result.stderr}")
    return result


def uvx(*args, **kwargs):
    return run("uvx", "--quiet", *args, **kwargs)


def render(answers, dest, *extra):
    """The template, rendered from the working tree into dest."""
    uvx(COPIER, "copy", "--quiet", "--vcs-ref", "HEAD", "--defaults", "--data-file", answers, *extra, ROOT, dest)


def data(answers):
    """copier's --data for answers: text as it is, the rest as YAML reads it."""
    pairs = [(key, value if isinstance(value, str) else json.dumps(value)) for key, value in answers.items()]
    return [arg for key, value in pairs for arg in ("--data", f"{key}={value}")]


# ---------------------------------------------------------------------------
# Rendered with each repository's answers
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def renders(tmp_path_factory):
    out = tmp_path_factory.mktemp("renders")
    for answers in ANSWERS:
        dest = out / answers.stem
        render(answers, dest)
        run("git", "init", "-q", dest)
    dest = out / "hicstuff-optional"
    render(FIXTURES / "answers" / "hicstuff.yml", dest, *data(OPTIONAL))
    run("git", "init", "-q", dest)
    return out


@pytest.fixture(params=RENDERS)
def rendered(request, renders):
    name = request.param.removesuffix("-optional")
    answers = yaml.safe_load((FIXTURES / "answers" / f"{name}.yml").read_text())
    if request.param.endswith("-optional"):
        answers.update(OPTIONAL)
    return renders / request.param, answers


def test_every_answer_file_answers_every_question(rendered):
    """--defaults never decides for a repository: each file answers each
    question it is asked."""
    path, answers = rendered
    config = yaml.safe_load((ROOT / "copier.yml").read_text())
    recorded = yaml.safe_load((path / ".copier-answers.yml").read_text())
    for question, spec in config.items():
        if question.startswith("_") or spec.get("when") is False or question not in recorded:
            continue
        assert question in answers, f"{path.name} does not answer {question}"


def test_what_is_written(rendered):
    path, answers = rendered
    files = {str(file.relative_to(path)) for file in path.rglob("*") if file.is_file() and ".git/" not in str(file)}
    for name in [
        ".copier-answers.yml", "pyproject.toml", "zensical.toml", "AGENTS.md", "CITATION.cff",
        "README.md", "CONTRIBUTING.md", ".pre-commit-config.yaml", ".editorconfig", ".gitattributes",
        ".gitignore", ".python-version", ".github/dependabot.yml", ".github/codecov.yml",
        ".github/zizmor.yml", ".github/workflows/ci.yml", ".github/workflows/changelog.yml",
        ".github/workflows/docs.yml", ".github/workflows/release.yml",
        ".github/workflows/dependabot-automerge.yml", ".github/workflows/retry-jobs-without-runner.yml",
        ".github/workflows/dependency-review.yml", "tests/test_docs.py", "docs/index.md", "docs/cli.md", "docs/changelog.md",
    ]:  # fmt: skip
        assert name in files, name
    # The API's one page, written once; none where the repository writes a
    # page per module, which an update would otherwise write again.
    assert (f"docs/api/{answers['package']}.md" in files) == (answers["api_pages"] == "package")
    assert ("Dockerfile" in files) == answers["image"] == (".dockerignore" in files)
    assert not [name for name in files if "CLAUDE" in name]
    # The formats page under the name the answers give it, in the nav too.
    page = answers.get("formats_page", "formats.md")
    assert f"docs/{page}" in files
    assert f'"File formats" = "{page}"' in (path / "zensical.toml").read_text()
    # CITATION.cff dates the version the answers give, when they date it.
    if "released" in answers:
        assert f'date-released: "{answers["released"]}"' in (path / "CITATION.cff").read_text()
    for file in path.rglob("*"):
        if file.is_file() and ".git/" not in str(file) and file.name != ".copier-answers.yml":
            assert not re.search(r"\[=|=\]|\[%|%\]|\[#|#\]", file.read_text()), file


def actionlint(*args, cwd):
    """actionlint, as the lint job runs it: with the pinned shellcheck."""
    return uvx("--from", ACTIONLINT, "--with", SHELLCHECK, "actionlint", *args, cwd=cwd, check=False)


def test_actionlint_runs_shellcheck(tmp_path):
    """actionlint checks every script with shellcheck, which flags a
    variable a script sets and never uses (SC2034)."""
    probe = "on: push\npermissions: {}\njobs:\n  probe:\n    runs-on: ubuntu-latest\n"
    (tmp_path / "probe.yml").write_text(probe + "    steps:\n      - run: unused=1\n")
    result = actionlint("probe.yml", cwd=tmp_path)
    assert "SC2034" in result.stdout, result.stdout + result.stderr


def test_the_workflows_pass_actionlint(rendered):
    path, _ = rendered
    result = actionlint(cwd=path)
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_workflows_pass_zizmor(rendered):
    path, _ = rendered
    result = uvx(ZIZMOR, "--offline", "--format", "plain", ".github/workflows", cwd=path, check=False)
    assert result.returncode == 0, result.stdout + result.stderr


def test_every_job_follows_the_conventions(rendered):
    """CONVENTIONS.md § 6: permissions at the top, a timeout on every job,
    pushes filtered to the default branch, no credentials left by checkout,
    no pull_request_target."""
    path, answers = rendered
    for workflow in (path / ".github" / "workflows").glob("*.yml"):
        content = yaml.safe_load(workflow.read_text())
        triggers = content[True]  # PyYAML reads `on` as True
        assert "permissions" in content, workflow.name
        assert "pull_request_target" not in triggers, workflow.name
        if isinstance(triggers, dict) and "push" in triggers and "branches" in (triggers["push"] or {}):
            assert triggers["push"]["branches"] == [answers["default_branch"]], workflow.name
        for name, job in content["jobs"].items():
            if "uses" not in job:
                assert "timeout-minutes" in job, f"{workflow.name}: {name}"
            for step in job.get("steps", []):
                if step.get("uses", "").startswith("actions/checkout@"):
                    assert step.get("with", {}).get("persist-credentials") is False, f"{workflow.name}: {name}"


def test_the_files_parse(rendered):
    path, answers = rendered
    pyproject = tomllib.loads((path / "pyproject.toml").read_text())
    project = pyproject["project"]
    assert project["name"] == answers["distribution"]
    assert project["scripts"] == {answers["command"]: answers["entry_point"]}
    assert ("version" in project) == (not answers["version_module"])
    assert project["license"] == answers["license"]
    assert pyproject["tool"]["ruff"]["line-length"] == answers["line_length"]
    assert pyproject["tool"]["bumpversion"]["current_version"] == answers["version"]
    zensical = tomllib.loads((path / "zensical.toml").read_text())
    options = zensical["project"]["plugins"]["mkdocstrings"]["handlers"]["python"]["options"]
    assert options["docstring_style"] == answers["docstring_style"]
    assert zensical["project"]["extra"]["release"] == answers["version"]
    for file in [*path.rglob("*.yml"), *path.rglob("*.yaml")]:
        if ".git/" not in str(file):
            yaml.safe_load(file.read_text())
    pre_commit = yaml.safe_load((path / ".pre-commit-config.yaml").read_text())
    # ruff is the locked one: no pre-commit repository of its own, so nothing
    # to keep equal to uv.lock, and Dependabot's bumps of it need no second edit.
    assert not [repo for repo in pre_commit["repos"] if "ruff-pre-commit" in repo["repo"]]
    local = {hook["id"]: hook for repo in pre_commit["repos"] if repo["repo"] == "local" for hook in repo["hooks"]}
    assert local["ruff-check"]["entry"].startswith("uv run --locked ruff check ")
    assert local["ruff-format"]["entry"].startswith("uv run --locked ruff format ")
    assert all(hook["language"] == "system" for hook in local.values())
    release = yaml.safe_load((path / ".github" / "workflows" / "release.yml").read_text())
    assert "ci" not in release["jobs"] and "needs" not in release["jobs"]["build"]
    # A pre-release makes no GitHub release, which Zenodo would archive, and
    # no image of it is latest.
    assert "needs.build.outputs.prerelease == 'false'" in release["jobs"]["github-release"]["if"]
    if answers["image"]:
        meta = next(step for step in release["jobs"]["image"]["steps"] if step.get("id") == "meta")
        tags = meta["with"]["tags"].splitlines()
        assert tags and all(tag.startswith(("type=pep440,", "type=raw,")) for tag in tags), tags
        assert all("prerelease == 'false'" in tag for tag in tags if "value=latest" in tag), tags
    ci = yaml.safe_load((path / ".github" / "workflows" / "ci.yml").read_text())
    assert "workflow_call" not in (ci.get("on") or ci.get(True))
    test_steps = [step.get("name") for step in ci["jobs"]["test"]["steps"]]
    assert ("The reports, through MultiQC" in test_steps) == bool(answers.get("multiqc_run"))
    assert ("integration" in ci["jobs"]) == bool(answers.get("conda_env"))
    # The whitespace hooks leave alone what the answers keep byte for byte.
    hooks = {hook["id"]: hook for repo in pre_commit["repos"] for hook in repo["hooks"]}
    for hook in ("trailing-whitespace", "end-of-file-fixer"):
        assert hooks[hook].get("exclude", "") == answers["whitespace_exclude"], hook
    # Maintainers only where the answers name some: none is not the authors.
    assert ("maintainers" in project) == bool(answers["maintainers"])
    years = f"{answers['copyright_years']} " if answers["copyright_years"] else ""
    assert zensical["project"]["site_author"] == answers["copyright_holder"]
    assert zensical["project"]["copyright"] == f"&copy; {years}{answers['copyright_holder']}"


def _kit():
    """The report kit, as dist/report holds it: it writes the reports' MultiQC
    files that CI's MultiQC step reads."""
    import importlib.util

    name = "chromokit_report_for_template_tests"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, ROOT / "dist" / "report" / "__init__.py")
        kit = importlib.util.module_from_spec(spec)
        # Its dataclasses look their module up while they are made.
        sys.modules[name] = kit
        # dist/ holds what the build writes, and no __pycache__.
        writes_bytecode = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        try:
            spec.loader.exec_module(kit)
        finally:
            sys.dont_write_bytecode = writes_bytecode
    return sys.modules[name]


def test_the_multiqc_step(renders, tmp_path):
    """CI's MultiQC step, as Actions runs it: MultiQC reads the reports that
    multiqc_run writes, the report kit's, and the step fails on a sample whose
    row holds none of the tool's columns, such as another tool's alone."""
    path = renders / "hicstuff-optional"
    steps = _steps(path, "ci.yml", "test")
    script = steps["The reports, through MultiQC"]["run"]
    kit = _kit()
    runs = tmp_path / "runs"
    runs.mkdir()
    hicstuff = kit.Tool(name="hicstuff", version="4.1.0", format_version=1, columns=[("pairs", "pairs", {"title": "Pairs"})])
    other = kit.Tool(name="other", version="1.0.0", format_version=1, columns=[("reads", "reads", {"title": "Reads"})])
    for name, tool, section in (("S1", hicstuff, "pairs"), ("S2", hicstuff, "pairs"), ("S3", other, "reads")):
        values = {"pairs": 1000} if section == "pairs" else {"reads": 2000}
        report = kit.Report(sections={"report": kit.report_section(tool, name), section: values})
        kit.write_mqc(report, runs / f"{name}.{tool.id}.report_mqc.yaml", tool)
    env = {**os.environ, "RUNNER_TEMP": str(tmp_path / "runner"), "RUNS": str(runs)}
    passed = run("bash", "-e", "-c", script, env=env, check=False)
    assert passed.returncode == 0, passed.stdout + passed.stderr
    assert "for sample in S1 S2; do" in script
    shutil.rmtree(tmp_path / "runner")
    failing = script.replace("for sample in S1 S2; do", "for sample in S1 S2 S3; do")
    failed = run("bash", "-e", "-c", failing, env=env, check=False)
    assert failed.returncode == 1, failed.stdout + failed.stderr
    assert "have no row for S3 with hicstuff's columns" in failed.stdout


def test_dependabot_keeps_the_floors(rendered):
    """uv's updates move uv.lock and leave the floors of pyproject.toml, which
    the default strategy raises whenever the project's description differs
    from its summary on PyPI (CONVENTIONS.md § 7)."""
    path, _ = rendered
    dependabot = yaml.safe_load((path / ".github" / "dependabot.yml").read_text())
    uv = next(update for update in dependabot["updates"] if update["package-ecosystem"] == "uv")
    assert uv["versioning-strategy"] == "increase-if-necessary"


@pytest.mark.skipif(shutil.which("jq") is None, reason="needs jq, which stands in for gh's --jq")
def test_dependabot_merges_itself_only_under_a_ruleset(tmp_path):
    """gh merges at once a pull request that nothing blocks, --auto or not, so
    uv's grouped pull request merges itself only where a ruleset requires
    checks on its base branch; a failed call to the API merges nothing. The
    step runs as Actions runs it, with a gh that answers as GitHub's rules API
    (GET /repos/{owner}/{repo}/rules/branches/{branch}) does."""
    workflow = ROOT / "template" / ".github" / "workflows" / "dependabot-automerge.yml"
    script = yaml.safe_load(workflow.read_text())["jobs"]["enable-automerge"]["steps"][-1]["run"]
    gh = tmp_path / "bin" / "gh"
    gh.parent.mkdir()
    gh.write_text('#!/bin/sh\necho "$*" >> "$CALLS"\nif [ "$1" = api ]; then jq "$4" "$RULES"; fi\n')
    gh.chmod(0o755)
    checks = {"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": "Lint"}]}}
    answers = {
        "a ruleset with required checks": [{"type": "deletion"}, checks, {"type": "non_fast_forward"}],
        "a ruleset without": [{"type": "deletion"}, {"type": "non_fast_forward"}],
        "no ruleset": [],
        "an error of the API": None,
    }
    for case, rules in answers.items():
        answer = tmp_path / f"{case}.json"
        if rules is not None:
            answer.write_text(json.dumps(rules))
        calls = tmp_path / f"{case}.calls"
        env = {
            **os.environ,
            "PATH": f"{gh.parent}{os.pathsep}{os.environ['PATH']}",
            "CALLS": str(calls),
            "RULES": str(answer),
            "REPO": "owner/repository",
            "BASE": "main",
            "PR_URL": "https://github.com/owner/repository/pull/1",
        }
        result = run("bash", "-eo", "pipefail", "-c", script, env=env, check=False)
        merged = "pr merge --auto --squash https://github.com/owner/repository/pull/1" in calls.read_text()
        assert merged == (case == "a ruleset with required checks"), (case, result.stdout, result.stderr)
        assert (result.returncode == 0) == (rules is not None), (case, result.stdout, result.stderr)


def test_the_citation_validates(rendered):
    path, _ = rendered
    result = uvx(CFFCONVERT, "--validate", "-i", path / "CITATION.cff", check=False)
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_defaults_follow_the_answers(tmp_path):
    """Without an answer of their own: the site's URL keeps the repository's
    name as it is written (GitHub Pages serves /tinyMapper/, and /tinymapper/
    is a 404), and its copyright holder is the first author."""
    answers = yaml.safe_load((FIXTURES / "answers" / "tinymapper.yml").read_text())
    for key in ("docs_url", "copyright_holder", "copyright_years"):
        del answers[key]
    file = tmp_path / "answers.yml"
    file.write_text(yaml.safe_dump(answers))
    render(file, tmp_path / "repository")
    zensical = tomllib.loads((tmp_path / "repository" / "zensical.toml").read_text())["project"]
    assert zensical["site_url"] == "https://js2264.github.io/tinyMapper/"
    assert zensical["site_author"] == answers["authors"][0]["name"]
    assert zensical["copyright"] == f"&copy; {answers['authors'][0]['name']}"


def test_the_docs_test_passes_ruff(rendered):
    """tests/test_docs.py is the repository's code: the repository's ruff,
    with the rendered configuration (its rules, its line length), passes it as
    written, from the repository, where its package is first-party."""
    path, answers = rendered
    # The package's module that the command runs, as the repository has it:
    # ruff resolves the whole module path to call it first-party.
    module = answers["entry_point"].split(":")[0].split(".")
    folder = path / ("src" if answers["src_layout"] else "")
    for depth in range(1, len(module)):
        (folder / Path(*module[:depth])).mkdir(parents=True, exist_ok=True)
        (folder / Path(*module[:depth]) / "__init__.py").touch()
    (folder / Path(*module[:-1]) / f"{module[-1]}.py").touch()
    lint = uvx(RUFF, "check", "--no-cache", "tests/test_docs.py", cwd=path, check=False)
    assert lint.returncode == 0, lint.stdout + lint.stderr
    form = uvx(RUFF, "format", "--no-cache", "--check", "--diff", "tests/test_docs.py", cwd=path, check=False)
    assert form.returncode == 0, form.stdout + form.stderr


@pytest.mark.parametrize(
    "answers",
    [FIXTURES / "answers" / "hicstuff.yml", FIXTURES / "answers" / "instagraal.yml", FIXTURES / "samples" / "docopt" / "answers.yml"],
    ids=["click", "scripts", "docopt"],
)
def test_the_docs_test_is_formatted_at_every_line_length(answers, tmp_path):
    """ruff formats tests/test_docs.py as the template writes it at every line
    length a repository has, from 79 (chromosight) to 130 (metaTOR): short
    statements, and no construct it would join. Otherwise every update would
    meet a reformatted file."""
    render(answers, tmp_path / "repository")
    path = tmp_path / "repository" / "tests" / "test_docs.py"
    ruff = uvx("--from", RUFF, "python", "-c", "from ruff.__main__ import find_ruff_bin; print(find_ruff_bin())").stdout.strip()
    formatted = []
    for length in range(79, 131):
        result = run(ruff, "format", "--isolated", "--line-length", length, "--check", path, check=False)
        if result.returncode != 0:
            formatted.append(length)
    assert not formatted, f"ruff reformats {path.name} at line lengths {formatted}"


def test_an_update_keeps_what_the_repository_owns(tmp_path):
    """Answering again (`copier update` does) leaves the files a repository
    owns once written, and rewrites the template's."""
    answers = FIXTURES / "answers" / "hicstuff.yml"
    dest = tmp_path / "repository"
    render(answers, dest)
    (dest / "README.md").write_text("# mine\n")
    (dest / "docs" / "cli.md").write_text("# mine\n")
    render(answers, dest, "--overwrite", "--data", "line_length=99")
    assert (dest / "README.md").read_text() == "# mine\n"
    assert (dest / "docs" / "cli.md").read_text() == "# mine\n"
    assert "line-length = 99" in (dest / "pyproject.toml").read_text()


# ---------------------------------------------------------------------------
# Applied to a sample package, as a repository applies it
# ---------------------------------------------------------------------------


def _locked_ruff(project):
    lock = (project / "uv.lock").read_text()
    return re.search(r'^name = "ruff"\nversion = "([^"]+)"', lock, re.M).group(1)


@pytest.fixture(scope="module", params=SAMPLES)
def sample(request, tmp_path_factory):
    """A sample package with the template applied, chromokit's kits added and
    its own dependencies locked: what a repository has once it has applied
    the template."""
    flavour = request.param
    project = tmp_path_factory.mktemp(f"sample-{flavour}") / "project"
    shutil.copytree(FIXTURES / "samples" / flavour, project, ignore=shutil.ignore_patterns("answers.yml"))
    answers_file = FIXTURES / "samples" / flavour / "answers.yml"
    answers = yaml.safe_load(answers_file.read_text())
    run("git", "init", "-q", "-b", answers["default_branch"], project)
    render(answers_file, project)
    chromokit = ["node", ROOT / "bin" / "chromokit.mjs"]
    repo = f"{answers['owner']}/{answers['repository']}"
    run(*chromokit, "init", "zensical", project, "--name", answers["project_name"], "--repo", repo, "--url", answers["docs_url"])
    run(*chromokit, "add", "report", project, "--package", answers["package"])
    # The repository's own: its dependencies, and its second command.
    if flavour == "scripts":
        pyproject = project / "pyproject.toml"
        text = pyproject.read_text()
        text = text.replace(
            'scriptkit = "scriptkit.cli:main"\n',
            'scriptkit = "scriptkit.cli:main"\nscriptkit-report = "scriptkit.cli:report"\n',
        )
        pyproject.write_text(text)
    run("uv", "add", "--quiet", *DEPENDENCIES[flavour], cwd=project)
    # pre-commit's ruff is the locked ruff: the lock takes the answer's.
    run("uv", "lock", "--quiet", "--upgrade-package", f"ruff=={answers['ruff_version']}", cwd=project)
    run("git", "add", "-A", cwd=project)
    return project, answers


def _steps(project, workflow, job):
    """The steps of a rendered job, by name."""
    content = yaml.safe_load((project / ".github" / "workflows" / workflow).read_text())
    return {step.get("name", step.get("uses")): step for step in content["jobs"][job]["steps"]}


def test_the_lock_and_the_environment(sample):
    project, _ = sample
    run("uv", "lock", "--check", cwd=project)
    run("uv", "sync", "--locked", "--quiet", cwd=project)


def test_the_tests_pass_and_test_docs_checks_the_reference(sample):
    """The package's tests, and the template's tests/test_docs.py, which reads
    the sample's own docs/cli.md."""
    project, answers = sample
    result = run("uv", "run", "--locked", "pytest", "-p", "no:cacheprovider", cwd=project, check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "test_docs.py" in result.stdout
    # A command the reference misses fails it.
    reference = project / "docs" / "cli.md"
    text = reference.read_text()
    first = re.search(r"^#{3,4} `[^`]+`.*$", text, re.M)
    reference.write_text(text.replace(first.group(0), "### `not-a-command`"))
    try:
        result = run("uv", "run", "--locked", "pytest", "-p", "no:cacheprovider", "--no-cov", "tests/test_docs.py", cwd=project, check=False)
    finally:
        reference.write_text(text)
    assert result.returncode != 0 and "not-a-command" in result.stdout


def test_test_docs_reads_sections_as_their_headings_nest(sample):
    """In the click sample's reference, a sub-section documents its command's
    options (`hello`'s --shout), two commands share a section (`fit fast` and
    `fit slow`), an example's comment is no heading, and a hidden alias
    (`fitting`) needs no section; an option documented in the sub-section of
    another command's section is not its own."""
    project, answers = sample
    if answers["cli"] != "click":
        pytest.skip("the click sample's reference")
    reference = project / "docs" / "cli.md"
    text = reference.read_text()
    row = "| `--shout/--no-shout` | off | In capitals. |\n"
    assert row in text and "#### `fit fast` and `fit slow`" in text
    moved = text.replace(row, "").replace("is hidden.\n", "is hidden.\n\n##### Shouting\n\n| Option |\n|---|\n" + row)
    reference.write_text(moved)
    try:
        result = run("uv", "run", "--locked", "pytest", "-p", "no:cacheprovider", "--no-cov", "tests/test_docs.py", cwd=project, check=False)
    finally:
        reference.write_text(text)
    assert result.returncode != 0
    assert "options of `hello` that docs/cli.md misses: ['--no-shout', '--shout']" in result.stdout
    assert "`data clean` --no-shout" in result.stdout


def test_ruff_and_ty_pass(sample):
    """The template's files and the package pass the template's ruff; the
    report kit is left out of ruff and ty."""
    project, answers = sample
    run("uv", "run", "--locked", "ruff", "check", ".", cwd=project)
    run("uv", "run", "--locked", "ruff", "format", "--check", ".", cwd=project)
    source = f"src/{answers['package']}" if answers["src_layout"] else answers["package"]
    assert (project / source / "_report" / "__init__.py").is_file()
    result = run("uv", "run", "--locked", "ty", "check", source.split("/")[0], cwd=project, check=False)
    assert result.returncode == 0, result.stdout + result.stderr


def test_pre_commit_passes_with_the_locked_ruff(sample):
    """pre-commit, with the hooks the template writes: ruff's run through
    `uv run --locked`, so they are the ruff of uv.lock, whichever version
    Dependabot has bumped it to, with no second place to edit."""
    project, _ = sample
    lint = _steps(project, "ci.yml", "lint")
    assert not [name for name in lint if "pre-commit" in name], "CI no longer checks a pin"
    result = run("uv", "run", "--locked", "pre-commit", "run", "--all-files", cwd=project, check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ruff check" in result.stdout and "ruff format" in result.stdout


def test_the_docs_build(sample):
    project, _ = sample
    result = run("uv", "run", "--locked", "--only-group", "docs", "zensical", "build", "--clean", "--strict", cwd=project, check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    run("node", ROOT / "bin" / "chromokit.mjs", "check", project)


def test_bump_my_version_finds_every_version(sample):
    """A dry run of a release: every file the configuration names holds the
    version it searches for."""
    project, _ = sample
    result = run(
        "uv", "run", "--locked", "bump-my-version", "bump", "minor", "--dry-run", "--allow-dirty", "--no-commit", "--no-tag", "-v",
        cwd=project, check=False,
    )  # fmt: skip
    assert result.returncode == 0, result.stdout + result.stderr


def test_a_release_candidate_then_its_release(sample, tmp_path):
    """`bump --new-version X.Y.Zrc1`, then `bump pre_n`: a candidate's version
    wherever a release's goes, `## Unreleased` left to the release, and a wheel
    release.yml takes for a pre-release. `bump pre_l` makes the release, and a
    release goes no further."""
    project, answers = sample
    repo = tmp_path / "repository"
    shutil.copytree(project, repo, ignore=shutil.ignore_patterns(".git", ".venv", "dist", "site", "release-notes.md"))
    changelog = repo / "docs" / "changelog.md"
    changelog.write_text(changelog.read_text().replace("## Unreleased\n", "## Unreleased\n\n### Added\n\n- A thing.\n"))
    unreleased = changelog.read_text()

    def bump(*args, check=True):
        """bump-my-version, from the sample's environment, on the copy."""
        command = ["uv", "run", "--project", project, "--locked", "bump-my-version", "bump", "--no-commit", "--no-tag"]
        return run(*command, *args, cwd=repo, check=check)

    def versions():
        """The version, in each file that holds one."""
        pyproject = tomllib.loads((repo / "pyproject.toml").read_text())
        found = {pyproject["tool"]["bumpversion"]["current_version"]}
        if answers["version_module"]:
            found.update(re.findall(r'__version__ = "([^"]+)"', (repo / answers["version_module"]).read_text()))
        else:
            found.add(pyproject["project"]["version"])
            name = re.escape(answers["distribution"])
            found.update(re.findall(rf'^name = "{name}"\nversion = "([^"]+)"', (repo / "uv.lock").read_text(), re.M))
        found.add(tomllib.loads((repo / "zensical.toml").read_text())["project"]["extra"]["release"])
        found.add(yaml.safe_load((repo / "CITATION.cff").read_text())["version"])
        return found

    major, minor, _ = answers["version"].split(".")
    release = f"{major}.{int(minor) + 1}.0"
    bump("--new-version", f"{release}rc1")
    assert versions() == {f"{release}rc1"}
    assert changelog.read_text() == unreleased
    bump("pre_n")
    assert versions() == {f"{release}rc2"}
    assert changelog.read_text() == unreleased
    # release.yml, on the candidate's tag: its wheel's version, a pre-release.
    run("uv", "build", "--quiet", "--wheel", "--out-dir", tmp_path / "dist", cwd=repo)
    step = _steps(repo, "release.yml", "build")["The tag is v, then the wheel's version"]["run"]
    output = tmp_path / "output"
    run("bash", "-e", "-c", step, cwd=tmp_path, env={**os.environ, "TAG": f"v{release}rc2", "GITHUB_OUTPUT": str(output)})
    assert output.read_text() == f"version={release}rc2\nprerelease=true\n"
    bump("pre_l")
    assert versions() == {release}
    dated = rf"## Unreleased\n\n## \[{re.escape(release)}\] - \d{{4}}-\d{{2}}-\d{{2}}\n\n### Added\n\n- A thing\.\n"
    assert re.search(dated, changelog.read_text()), changelog.read_text()
    further = bump("pre_l", check=False)
    assert further.returncode != 0 and "maximum value" in further.stdout + further.stderr


def test_the_release_builds_and_checks(sample, tmp_path):
    """release.yml's checks on a version: the build, twine, the tag against
    the wheel's version, the changelog's section (appendix B.2; a candidate's
    is `## Unreleased`), the sdist's test data."""
    project, answers = sample
    dist = tmp_path / "dist"
    run("uv", "build", "--quiet", "--out-dir", dist, cwd=project)
    uvx(TWINE, "check", "--strict", *dist.glob("*.whl"), *dist.glob("*.tar.gz"))
    wheel = next(dist.glob("*.whl"))
    listing = run("python3", "-c", "import sys, zipfile; print('\\n'.join(zipfile.ZipFile(sys.argv[1]).namelist()))", wheel).stdout
    assert f"{answers['package']}/_report/base.html.j2" in listing
    sdist = next(dist.glob("*.tar.gz"))
    files = run("tar", "-tzf", sdist).stdout
    assert ("/tests/data/" in files) == answers["sdist_test_data"]
    # The tag is v and the wheel's version, which is no pre-release.
    steps = _steps(project, "release.yml", "build")
    tag_step = steps["The tag is v, then the wheel's version"]["run"]
    output = tmp_path / "output"
    env = {**os.environ, "GITHUB_OUTPUT": str(output)}
    run("bash", "-e", "-c", tag_step, cwd=tmp_path, env={**env, "TAG": f"v{answers['version']}"})
    assert output.read_text() == f"version={answers['version']}\nprerelease=false\n"
    wrong = run("bash", "-e", "-c", tag_step, cwd=tmp_path, env={**env, "TAG": "v9.9.9"}, check=False)
    assert wrong.returncode == 1 and f"is not v{answers['version']}" in wrong.stdout
    # The changelog's section for a version, as release.yml extracts it; a
    # candidate's is `## Unreleased`, which its bump leaves to the release.
    changelog = project / "docs" / "changelog.md"
    before = changelog.read_text()
    notes = project / "release-notes.md"

    def section(version, prerelease):
        env = {**os.environ, "VERSION": version, "PRERELEASE": prerelease}
        return run("bash", "-e", "-c", steps["The changelog's section for it"]["run"], cwd=project, env=env, check=False)

    # The wheel, in a clean environment: the main command's --version, and
    # every console script's --help.
    runner = tmp_path / "runner"
    runner.mkdir()
    smoke = run("bash", "-e", "-c", steps["The wheel, installed in a clean environment, runs"]["run"], cwd=tmp_path, env={**os.environ, "RUNNER_TEMP": str(runner)})
    scripts = tomllib.loads((project / "pyproject.toml").read_text())["project"]["scripts"]
    assert all(f"{script} --help" in smoke.stdout for script in scripts), smoke.stdout
    try:
        changelog.write_text(before.replace("## Unreleased\n", "## Unreleased\n\n## [9.9.9] - 2026-11-26\n\n### Added\n\n- A thing.\n"))
        assert section("9.9.9", "false").returncode == 0
        assert notes.read_text().strip() == "### Added\n\n- A thing."
        missing = section("9.9.8", "false")
        assert missing.returncode == 1 and "has nothing under ## [9.9.8]" in missing.stdout
        empty = section("9.9.9rc1", "true")
        assert empty.returncode == 1 and "has nothing under ## Unreleased" in empty.stdout
        changelog.write_text(before.replace("## Unreleased\n", "## Unreleased\n\n### Fixed\n\n- Another thing.\n"))
        assert section("9.9.9rc1", "true").returncode == 0
        assert notes.read_text().strip() == "### Fixed\n\n- Another thing."
    finally:
        changelog.write_text(before)
        notes.unlink(missing_ok=True)


def test_the_install_job(sample, tmp_path):
    """The install job's scripts, as the workflow writes them, on this
    machine: the wheel, installed from wheels in a fresh environment, every
    command's --help and the main one's --version (with nothing on PATH when
    nothing outside PyPI is needed), and the short real run."""
    project, answers = sample
    steps = _steps(project, "ci.yml", "install")
    python = tmp_path / "python"
    run("uv", "venv", "--quiet", "--seed", "--python", "3.13", python)
    env = {
        **os.environ,
        "PATH": f"{python / 'bin'}:{os.environ['PATH']}",
        "RUNNER_TEMP": str(tmp_path),
        "RUNNER_OS": "Linux",
        "PYTHON": "3.13",
    }
    for name in ["The wheel", "Installed from wheels, in a fresh environment"]:
        run("bash", "-e", "-c", steps[name]["run"], cwd=project, env=env)
    answers_step = next(name for name in steps if name.startswith("Every command answers --help"))
    result = run("bash", "-e", "-c", steps[answers_step]["run"], cwd=project, env=env)
    assert f"{answers['command']} --help" in result.stdout
    if answers["install_run"]:
        run("bash", "-e", "-c", steps["A short real run"]["run"], cwd=project, env=env)
    shutil.rmtree(project / "dist", ignore_errors=True)
