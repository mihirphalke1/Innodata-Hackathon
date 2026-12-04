"""Seeded Click recipes for token conversion and environment-value parsing."""

from pathlib import Path
from random import Random
from textwrap import dedent

from .models import Mutant, Recipe, replace_once

TYPES_PATH = "src/click/types.py"
CORE_PATH = "src/click/core.py"

CHOICE_INIT = """\
    def __init__(
        self, choices: cabc.Iterable[_ValueT_co], case_sensitive: bool = True
    ) -> None:
        self.choices = tuple(choices)
        self.case_sensitive = case_sensitive
"""

CHOICE_MATCH = """\
        try:
            return next(
                original
                for original, normalized in normalized_mapping.items()
                if normalized == normed_value
            )
        except StopIteration:
            self.fail(
                self.get_invalid_choice_message(value=value, ctx=ctx),
                param=param,
                ctx=ctx,
            )
"""

CHOICE_MATCH_WITH_PREFIX = """\
        for original, normalized in normalized_mapping.items():
            if normalized == normed_value:
                return original

        if self.allow_prefix and len(normed_value) >= self.min_prefix_length:
            matches = [
                original for original, normalized in normalized_mapping.items()
                if normalized.startswith(normed_value)
            ]
            if len(matches) == 1:
                return matches[0]
            if matches:
                choices = ", ".join(repr(normalized_mapping[item]) for item in matches)
                self.fail(
                    _("Ambiguous choice {value!r}; matches {choices}.").format(
                        value=value, choices=choices
                    ),
                    param=param,
                    ctx=ctx,
                )

        self.fail(
            self.get_invalid_choice_message(value=value, ctx=ctx),
            param=param,
            ctx=ctx,
        )
"""


def _choice_recipe(baseline: Path, minimum: int) -> Recipe:
    ambiguous = "provision-"[:max(minimum, 3)]
    source = (baseline / TYPES_PATH).read_text()
    init = f"""\
    def __init__(
        self,
        choices: cabc.Iterable[_ValueT_co],
        case_sensitive: bool = True,
        *,
        allow_prefix: bool = False,
        min_prefix_length: int = {minimum},
    ) -> None:
        if type(min_prefix_length) is not int or min_prefix_length < 1:
            raise ValueError("min_prefix_length must be a positive integer")
        self.choices = tuple(choices)
        self.case_sensitive = case_sensitive
        self.allow_prefix = allow_prefix
        self.min_prefix_length = min_prefix_length
"""
    source = replace_once(source, CHOICE_INIT, init)
    exact_first = "            if normalized == normed_value:\n"
    unique_only = "            if len(matches) == 1:\n"
    source = replace_once(source, CHOICE_MATCH, CHOICE_MATCH_WITH_PREFIX)
    source = replace_once(
        source,
        "        insensitive. Defaults to true.\n",
        f"""\
        insensitive. Defaults to true.
    :param allow_prefix: Accept a unique normalized prefix after trying exact choices.
    :param min_prefix_length: Minimum normalized prefix length. Defaults to {minimum}.
""",
    )
    instruction = dedent(f"""\
        # Accept unique abbreviations in Click choices

        A CLI that accepts a long deployment profile name should allow maintainers to
        opt in to unambiguous abbreviations. Add keyword-only `allow_prefix` and
        `min_prefix_length` options to `click.Choice`.

        - Keep exact matching as the default (`allow_prefix=False`). An exact
          normalized match always wins, including when another choice starts with it.
        - When enabled, if there is no exact match, accept an input only if its
          normalized text is at least {minimum} characters by default and is the
          prefix of exactly one normalized choice. A caller can configure a different
          positive integer via `min_prefix_length`. Reject invalid thresholds with
          `ValueError`.
        - Use the existing choice normalization for the entered text and choices.
          Preserve case sensitivity, context token normalization, and the original
          choice object returned to the command, including enum members.
        - An ambiguous prefix is an ordinary Click bad-parameter usage error. Its
          message must state that it is ambiguous and identify the matching
          normalized choices in declaration order. Exclude unrelated choices. A
          too-short prefix or an input with no match gets the existing invalid
          choice error.
        - Leave choice help, completion and existing exact-only behavior unchanged.
        """)
    tests = dedent(fr"""
        import enum

        import click
        import pytest
        from click.testing import CliRunner


        def test_unique_normalized_prefix():
            class Profile(enum.Enum):
                PROD_FAST = "high"
                STAGING = "sandbox"

            @click.command(context_settings={{
                "token_normalize_func": lambda s: s.replace("-", "_"),
            }})
            @click.option("--profile", type=click.Choice(
                Profile, case_sensitive=False, allow_prefix=True
            ))
            def run(profile):
                assert profile is Profile.PROD_FAST
                click.echo(profile.value)

            result = CliRunner().invoke(run, ["--profile", "ProD-f"])
            assert result.exit_code == 0
            assert result.output == "high\n"


        def test_exact_value_beats_prefix():
            choice = click.Choice(["Production", "Prod"], case_sensitive=False, allow_prefix=True)
            assert choice.convert("PROD", None, None) == "Prod"


        def test_ambiguous_prefix_lists_matches():
            @click.command()
            @click.option("--profile", type=click.Choice(
                ["provision-west", "provision-east", "staging"], allow_prefix=True
            ))
            def run(profile):
                click.echo(profile)

            result = CliRunner().invoke(run, ["--profile", {ambiguous!r}])
            assert result.exit_code == 2
            assert "ambiguous" in result.output.lower()
            first_match = result.output.index("provision-west")
            assert first_match < result.output.find("provision-east", first_match)
            assert "staging" not in result.output


        def test_minimum_prefix_and_opt_out():
            enabled = click.Choice(["long-value"], allow_prefix=True)
            with pytest.raises(click.BadParameter):
                enabled.convert({"long-value"[: minimum - 1]!r}, None, None)
            assert enabled.convert({"long-value"[:minimum]!r}, None, None) == "long-value"

            short = click.Choice(["long-value"], allow_prefix=True, min_prefix_length=1)
            assert short.convert("l", None, None) == "long-value"
            with pytest.raises(click.BadParameter):
                short.convert("", None, None)

            disabled = click.Choice(["long-value"], allow_prefix=False, min_prefix_length=1)
            with pytest.raises(click.BadParameter):
                disabled.convert("long", None, None)
            assert disabled.convert("long-value", None, None) == "long-value"

            for invalid in (0, -1, 2.5, True):
                with pytest.raises(ValueError):
                    click.Choice(["long-value"], allow_prefix=True, min_prefix_length=invalid)
        """).lstrip("\n")
    return Recipe(
        id="choice-prefix",
        title="Unique choice abbreviations",
        summary="Accept unambiguous abbreviations while preserving exact-match priority.",
        instruction=instruction,
        feature_tests=tests,
        feature_ids=(
            "test_unique_normalized_prefix",
            "test_exact_value_beats_prefix",
            "test_ambiguous_prefix_lists_matches",
            "test_minimum_prefix_and_opt_out",
        ),
        regressions=(
            "tests/test_options.py::test_missing_choice",
            "tests/test_options.py::test_case_insensitive_choice",
            "tests/test_options.py::test_case_insensitive_choice_returned_exactly",
            "tests/test_options.py::test_option_help_preserve_paragraphs",
        ),
        changes={TYPES_PATH: source},
        mutants=(
            Mutant(
                id="prefix-before-exact",
                label="Treat an exact value as a prefix when abbreviations are enabled",
                test_id="test_exact_value_beats_prefix",
                changes={TYPES_PATH: replace_once(
                    source, exact_first,
                    "            if normalized == normed_value and not self.allow_prefix:\n",
                )},
            ),
            Mutant(
                id="accept-first-prefix",
                label="Accept the first match when a prefix is ambiguous",
                test_id="test_ambiguous_prefix_lists_matches",
                changes={TYPES_PATH: replace_once(source, unique_only, "            if matches:\n")},
            ),
        ),
        variation=f"Accept prefixes of at least {minimum} normalized characters by default.",
    )


OPTION_DECL = """\
        show_choices: bool = True,
        show_envvar: bool = False,
        deprecated: bool | str = False,
        **attrs: t.Any,
"""

SPLIT_ENVVAR = """\
        if value_depth > 0:
            multi_rv = self.type.split_envvar_value(rv)
            if self.multiple and self.nargs != 1:
                multi_rv = batch(multi_rv, self.nargs)  # type: ignore[assignment]
"""


def _envvar_recipe(baseline: Path, keep_empty: bool, strip_fields: bool) -> Recipe:
    policy = "preserve empty fields" if keep_empty else "discard empty fields"
    fields = ["red", " ", "  dark blue ", ""]
    if strip_fields:
        fields = [field.strip() for field in fields]
    sample_tuple = tuple(field for field in fields if keep_empty or field)
    whitespace = (
        "Strip leading and trailing whitespace from every field first, so a field of"
        " only whitespace becomes empty. Keep whitespace inside a field verbatim"
        if strip_fields else
        "Keep every field verbatim, including surrounding whitespace; a field of only"
        " whitespace is not empty"
    )
    source = (baseline / CORE_PATH).read_text()
    source = replace_once(
        source,
        OPTION_DECL,
        OPTION_DECL.replace(
            "        **attrs: t.Any,\n",
            "        envvar_delimiter: str | None = None,\n"
            "        **attrs: t.Any,\n",
        ),
    )
    assignment_anchor = "        self.show_envvar = show_envvar\n"
    source = replace_once(source, assignment_anchor, assignment_anchor + """\
        if envvar_delimiter is not None and (
            not isinstance(envvar_delimiter, str) or not envvar_delimiter
        ):
            raise ValueError("envvar_delimiter must be a nonempty string or None")
        self.envvar_delimiter = envvar_delimiter
""")
    opening_guard = "        if value_depth > 0:\n"
    group_guard = """\
                if self.multiple and self.nargs != 1 and len(multi_rv) % self.nargs:
                    raise BadParameter(
                        _("Expected complete groups of {size} envvar fields.").format(
                            size=self.nargs
                        ),
                        ctx=ctx,
                        param=self,
                    )
"""
    split = """\
        if value_depth > 0:
            if self.envvar_delimiter is None:
                multi_rv = self.type.split_envvar_value(rv)
            else:
                multi_rv = rv.split(self.envvar_delimiter)
"""
    if strip_fields:
        split += "                multi_rv = [field.strip() for field in multi_rv]\n"
    if not keep_empty:
        split += "                multi_rv = [field for field in multi_rv if field]\n"
    split += group_guard + SPLIT_ENVVAR[SPLIT_ENVVAR.index("            if self.multiple"):]
    source = replace_once(source, SPLIT_ENVVAR, split)
    instruction = dedent(f"""\
        # Configure how individual options split environment values

        A CLI may load a repeatable option from a delimited environment setting
        where a value itself can contain spaces. Add an optional
        `envvar_delimiter` string to `click.Option` and the `@click.option` decorator.

        - The default is `None`. Existing behavior, including the type's native
          environment splitting rule, remains the default.
        - An explicit nonempty delimiter is a literal string, including when it
          has multiple characters. For an environment value that Click would
          already split (a repeated option or one with `nargs` other than 1), use
          this delimiter instead of the type's native splitter. This applies to
          named environment variables and variables found via the automatic prefix.
        - After the literal split: {whitespace}. Then {policy}. Do both before
          grouping and conversion.
        - Preserve normal conversion and grouping, including composite tuple
          types. When a custom-delimited repeated option expects multiple values per
          occurrence, reject a trailing partial group as a Click bad-parameter
          usage error instead of dropping the extra fields. Identify the necessary
          group size in that message. Existing invalid-value and arity errors
          continue to apply.
        - Do not split ordinary scalar options, command-line tokens, or values from
          defaults as part of this feature. Preserve command-line precedence,
          existing flag handling and the current semantics of an unset or empty
          environment variable. Reject an empty delimiter or a non-string delimiter
          with `ValueError` at option declaration time.
        """)
    tests = dedent(fr"""
        import click
        import pytest
        from click.testing import CliRunner


        def test_custom_separator_repeated():
            @click.command()
            @click.option("--tag", envvar="APP_TAG", multiple=True, envvar_delimiter="||")
            def cli(tag):
                click.echo(repr(tag))

            result = CliRunner().invoke(cli, [], env={{"APP_TAG": "red|| ||  dark blue ||"}})
            assert result.exit_code == 0
            assert result.output == repr({sample_tuple!r}) + "\n"


        def test_fixed_and_repeated_tuple_groups():
            @click.command()
            @click.option("--point", type=(str, int), envvar="APP_POINT", envvar_delimiter="|")
            @click.option("--row", type=(str, int), multiple=True, envvar="APP_ROWS", envvar_delimiter="|")
            def cli(point, row):
                click.echo(repr((point, row)))

            runner = CliRunner()
            result = runner.invoke(cli, [], env={{"APP_POINT": "one|1", "APP_ROWS": "one|1|two|2"}})
            assert result.exit_code == 0
            assert result.output == "(('one', 1), (('one', 1), ('two', 2)))\n"

            broken = runner.invoke(cli, [], env={{"APP_POINT": "one|1", "APP_ROWS": "one|1|tail"}})
            assert broken.exit_code == 2
            assert "--row" in broken.output
            assert "2" in broken.output


        def test_scalar_and_command_line_unchanged():
            @click.command(context_settings={{"auto_envvar_prefix": "APP"}})
            @click.option("--tag", multiple=True, envvar_delimiter="|")
            @click.option("--title", envvar_delimiter="|")
            def cli(tag, title):
                click.echo(repr((tag, title)))

            runner = CliRunner()
            env = {{"APP_TAG": "a|b", "APP_TITLE": "left|right"}}
            result = runner.invoke(cli, [], env=env)
            assert result.exit_code == 0
            assert result.output == "(('a', 'b'), 'left|right')\n"
            result = runner.invoke(cli, ["--tag", "x|y"], env=env)
            assert result.exit_code == 0
            assert result.output == "(('x|y',), 'left|right')\n"


        def test_delimiter_absent_and_bad_configuration():
            class ColonSplit(click.ParamType):
                envvar_list_splitter = ":"

            @click.command()
            @click.option("--tag", envvar="APP_TAG", multiple=True, type=ColonSplit(), envvar_delimiter=None)
            @click.option("--other", envvar="APP_OTHER", multiple=True, default=("one|two",), envvar_delimiter="|")
            def cli(tag, other):
                click.echo(repr((tag, other)))

            result = CliRunner().invoke(cli, [], env={{"APP_TAG": "a:b", "APP_OTHER": ""}})
            assert result.exit_code == 0
            assert result.output == "(('a', 'b'), ('one|two',))\n"
            for invalid in ("", 2):
                with pytest.raises(ValueError):
                    click.Option(["--tag"], multiple=True, envvar_delimiter=invalid)
        """).lstrip("\n")
    return Recipe(
        id="envvar-delimiter",
        title="Per-option environment delimiters",
        summary="Read multi-value options from custom-delimited environment variables.",
        instruction=instruction,
        feature_tests=tests,
        feature_ids=(
            "test_custom_separator_repeated",
            "test_fixed_and_repeated_tuple_groups",
            "test_scalar_and_command_line_unchanged",
            "test_delimiter_absent_and_bad_configuration",
        ),
        regressions=(
            "tests/test_options.py::test_nargs_tup_composite_mult",
            "tests/test_options.py::test_multiple_envvar",
            "tests/test_options.py::test_envvar_container_type",
            "tests/test_options.py::test_toupper_envvar_prefix",
            "tests/test_options.py::test_nargs_envvar",
        ),
        changes={CORE_PATH: source},
        mutants=(
            Mutant(
                id="split_scalar",
                label="Split scalar environment settings whenever a delimiter is set",
                test_id="test_scalar_and_command_line_unchanged",
                changes={CORE_PATH: replace_once(
                    source, opening_guard,
                    "        if value_depth > 0 or self.envvar_delimiter is not None:\n",
                )},
            ),
            Mutant(
                id="drop_partial_group",
                label="Silently discard a repeated tuple's trailing partial group",
                test_id="test_fixed_and_repeated_tuple_groups",
                changes={CORE_PATH: replace_once(source, group_guard, "")},
            ),
        ),
        variation=f"On a custom literal delimiter, {'strip' if strip_fields else 'keep'} field whitespace and {policy}.",
    )


CHOICE_POLICIES = tuple({"minimum": minimum} for minimum in (2, 3, 4))
ENVVAR_POLICIES = tuple(
    {"keep_empty": keep_empty, "strip_fields": strip_fields}
    for keep_empty in (True, False) for strip_fields in (False, True)
)


def build_family(family: str, baseline: Path, policy: dict) -> Recipe:
    builders = {"choice-prefix": _choice_recipe, "envvar-delimiter": _envvar_recipe}
    return builders[family](baseline, **policy)


def policies(family: str) -> tuple[dict, ...]:
    return {"choice-prefix": CHOICE_POLICIES, "envvar-delimiter": ENVVAR_POLICIES}[family]


def choose_policies(seed: int) -> dict[str, dict]:
    return {
        "choice-prefix": Random(f"{seed}:choice-prefix").choice(CHOICE_POLICIES),
        "envvar-delimiter": Random(f"{seed}:envvar-delimiter").choice(ENVVAR_POLICIES),
    }


def build_recipes(baseline: Path, seed: int) -> list[Recipe]:
    return [
        build_family(family, baseline, policy) for family, policy in choose_policies(seed).items()
    ]
