"""Repository-aware recipes for Click's help, parsing, and dispatch."""

from pathlib import Path
from random import Random
from textwrap import dedent, indent

from .models import Mutant, Recipe, replace_once

CORE = "src/click/core.py"


def _method(code: str) -> str:
    return indent(dedent(code).strip("\n"), "    ") + "\n"


def _tests(code: str) -> str:
    return (
        "import click\nimport pytest\nfrom click.testing import CliRunner\n\n"
        + dedent(code).lstrip("\n")
    )


def _help_recipe(source: str, alphabetical: bool) -> Recipe:
    order = "alphabetical heading order" if alphabetical else "order of first visible declaration"
    old_format = _method('''
        def format_options(self, ctx: Context, formatter: HelpFormatter) -> None:
            """Writes all the options into the formatter if they exist."""
            opts = []
            for param in self.get_params(ctx):
                rv = param.get_help_record(ctx)
                if rv is not None and not isinstance(param, Argument):
                    opts.append(rv)

            if opts:
                with formatter.section(_("Options")):
                    formatter.write_dl(opts)
    ''')
    new_format = _method('''
        def format_options(self, ctx: Context, formatter: HelpFormatter) -> None:
            """Writes each populated option help section."""
            ungrouped = []
            sections: dict[str, list[tuple[str, str]]] = {}

            for param in self.get_params(ctx):
                if isinstance(param, Argument):
                    continue

                record = param.get_help_record(ctx)

                if record is not None:
                    heading = getattr(param, "help_group", None)
                    if heading:
                        sections.setdefault(heading, []).append(record)
                    else:
                        ungrouped.append(record)

            if ungrouped:
                with formatter.section(_("Options")):
                    formatter.write_dl(ungrouped)

            HEADINGS

            for heading in headings:
                with formatter.section(heading):
                    formatter.write_dl(sections[heading])
    ''')
    headings = "headings = sorted(sections)" if alphabetical else "headings = sections"
    opposite = "headings = sections" if alphabetical else "headings = sorted(sections)"
    option_start = source.index("class Option(Parameter):")
    option = source[option_start:]
    option = replace_once(
        option,
        "        deprecated: bool | str = False,\n        **attrs: t.Any,\n",
        "        deprecated: bool | str = False,\n        *,\n"
        "        help_group: str | None = None,\n        **attrs: t.Any,\n",
    )
    option = replace_once(
        option, "        self.hidden = hidden\n",
        "        self.hidden = hidden\n        self.help_group = help_group\n",
    )
    gold = replace_once(source[:option_start] + option, old_format, new_format.replace("HEADINGS", headings))
    flat = replace_once(
        gold, '                heading = getattr(param, "help_group", None)\n',
        "                heading = None\n",
    )
    inverted = replace_once(gold, "        " + headings + "\n", "        " + opposite + "\n")
    expected = ("Access:", "Network:") if alphabetical else ("Network:", "Access:")
    feature_tests = _tests(r'''
        def grouped_option(*names, help_group, **attrs):
            try:
                return click.Option(names, help_group=help_group, **attrs)
            except TypeError as error:
                pytest.fail(f"Option must accept help_group: {error}")

        def show_help(*params):
            command = click.Command("ship", params=list(params))
            result = CliRunner().invoke(command, ["--help"])
            assert result.exit_code == 0, result.output
            return result.output

        def test_group_order():
            output = show_help(
                grouped_option("--zone", "--region", help_group="Network"),
                grouped_option("--identity", help_group="Access"),
                grouped_option("--api", help_group="Network"),
            )
            headings = [line for line in output.splitlines()
                        if line in {"Access:", "Network:"}]
            assert headings == list(EXPECTED_ORDER), output
            assert output.count("Network:") == 1
            network = output.partition("Network:")[2].split("\n\n", 1)[0]
            assert network.index("--zone") < network.index("--api")
            assert "--region" in network
            assert "--identity" not in network

        def test_hidden_and_default_sections():
            output = show_help(
                grouped_option("--project", help_group="Delivery"),
                grouped_option("--token", help_group="Internal", hidden=True),
                click.Option(["--verbose"]),
                click.Argument(["name"], help="Parcel name"),
            )
            assert output.count("Options:") == 1, output
            assert "Delivery:" in output, output
            assert output.index("Options:") < output.index("Delivery:")
            standard = output.partition("Options:")[2].split("\n\n", 1)[0]
            assert "--help" in standard and "--verbose" in standard
            assert "--project" not in standard
            assert "Internal:" not in output and "--token" not in output
            assert "Positional arguments:" in output
            assert "Parcel name" in output

        def test_group_invocation():
            @click.command()
            @click.option("--target", help_group="Delivery")
            def ship(target):
                click.echo(f"accepted {target}")

            result = CliRunner().invoke(ship, ["--target", "north"])
            assert result.exit_code == 0, result.output
            assert result.output == "accepted north\n"
            help_result = CliRunner().invoke(ship, ["--help"])
            assert "Delivery:" in help_result.output
    ''').replace("EXPECTED_ORDER", repr(expected))
    return Recipe(
        id="grouped-option-help",
        title="Group options in CLI help",
        summary="Organize large help pages without changing argument parsing.",
        instruction=dedent(f'''
            # Group options in CLI help

            Command authors want to separate options by purpose on their --help pages.

            1. Add a keyword-only help_group: str | None = None argument to click.Option. The @click.option decorator must accept it too.
            2. Put visible options without a heading in the existing Options section. Keep this section first when populated, including automatic --help when enabled.
            3. Put each visible option with a nonempty custom heading in a section titled with that exact heading. Emit custom sections in {order}. Preserve original row order within each heading and list alternate spellings in the existing row format.
            4. Omit hidden options and any resulting empty section. Keep positional argument rendering independent. With no custom headings, existing help output and parsing must stay unchanged.

            Use None or the empty string for ungrouped options. Custom headings differ from Options. Several options can share a heading. No new dependencies are needed.
        ''').strip() + "\n",
        feature_tests=feature_tests,
        feature_ids=("test_group_order", "test_hidden_and_default_sections", "test_group_invocation"),
        regressions=(
            "tests/test_formatting.py::test_basic_functionality",
            "tests/test_formatting.py::test_wrapping_long_options_strings",
            "tests/test_formatting.py::test_formatting_empty_help_lines",
            "tests/test_arguments.py::test_argument_help",
            "tests/test_commands.py::test_help_param_priority",
        ),
        changes={CORE: gold},
        mutants=(
            Mutant(
                id="flatten-grouped-options", label="Treat every help row as ungrouped",
                test_id="test_hidden_and_default_sections", changes={CORE: flat},
            ),
            Mutant(
                id="wrong-heading-order", label="Use the other custom heading order",
                test_id="test_group_order", changes={CORE: inverted},
            ),
        ),
        variation=f"Custom sections use {order}",
    )


def _relationship_recipe(source: str, exclusive: bool) -> Recipe:
    relation = "at_most_one" if exclusive else "all_or_none"
    formal = (
        "reject any invocation with more than one member present"
        if exclusive else
        "reject any invocation with some but not all members present"
    )
    condition = "len(present) > 1" if exclusive else "0 < len(present) < len(names)"
    first_use = ["--no-color", "--port", "0"] if exclusive else ["--no-color"]
    accepted_use = ["--no-color"] if exclusive else ["--no-color", "--port", "0"]
    environment_use = ["--no-color"] if exclusive else []
    command_start = source.index("class Command:\n")
    group_start = source.index("class Group(Command):\n")
    command = source[command_start:group_start]
    command = replace_once(
        command, "        deprecated: bool | str = False,\n    ) -> None:\n",
        "        deprecated: bool | str = False,\n        *,\n"
        "        option_relationships: cabc.Sequence[tuple[str, ...]] = (),\n"
        "    ) -> None:\n",
    )
    declaration_checks = indent(dedent('''
        self.deprecated = deprecated
        self.option_relationships = tuple(option_relationships)

        if self.option_relationships:
            option_names = {
                param.name for param in self.params if isinstance(param, Option)
            }

            for relationship in self.option_relationships:
                if len(relationship) < 3 or relationship[0] != RELATION:
                    raise ValueError("Invalid option relationship")

                names = relationship[1:]
                if len(set(names)) != len(names) or not set(names) <= option_names:
                    raise ValueError("Relationship members must be distinct declared option names")
    ''').strip("\n").replace("RELATION", repr(relation)), "        ") + "\n"
    command = replace_once(command, "        self.deprecated = deprecated\n", declaration_checks)
    callsite = "        ctx.args = args\n        ctx._opt_prefixes.update(parser._opt_prefixes)\n"
    command = replace_once(
        command, callsite,
        "        if self.option_relationships and not ctx.resilient_parsing:\n"
        "            self._validate_option_relationships(ctx)\n\n" + callsite,
    )
    method = _method('''
        def _validate_option_relationships(self, ctx: Context) -> None:
            provided_sources = {ParameterSource.COMMANDLINE, ParameterSource.ENVIRONMENT}

            for rule, *names in self.option_relationships:
                present = [
                    name for name in names
                    if ctx.get_parameter_source(name) in provided_sources
                ]

                if CONDITION:
                    ctx.fail(
                        _("Option relationship {rule} violated: {names}.").format(
                            rule=rule, names=", ".join(names)
                        )
                    )
    ''').replace("CONDITION", condition)
    invoke = "    def invoke(self, ctx: Context) -> t.Any:\n"
    command = replace_once(command, invoke, method + "\n" + invoke)
    gold = source[:command_start] + command + source[group_start:]
    truthy = replace_once(
        gold, "            present = [\n"
        "                name for name in names\n"
        "                if ctx.get_parameter_source(name) in provided_sources\n"
        "            ]\n",
        "            present = [name for name in names if ctx.params.get(name)]\n",
    )
    ignored = replace_once(
        gold, "        provided_sources = {ParameterSource.COMMANDLINE, ParameterSource.ENVIRONMENT}\n",
        "        provided_sources = {ParameterSource.COMMANDLINE}\n",
    )
    feature_tests = _tests(r'''
        def make_cli(relationship=None, *, port_type=int):
            if relationship is None:
                relationship = (RELATION, "color", "port")

            def run(color, port):
                click.echo(f"accepted {color} {port}")

            return click.Command(
                "deploy",
                params=[
                    click.Option(["--color/--no-color"], default=False),
                    click.Option(["--port"], type=port_type, default=0, envvar="DELIVERY_PORT"),
                ],
                callback=run,
                option_relationships=(relationship,),
            )

        def test_relationship_rejects_selected_values():
            cli = make_cli()
            runner = CliRunner()
            result = runner.invoke(cli, FIRST_USE, env={"DELIVERY_PORT": None})
            assert result.exit_code == 2, result.output
            assert "color" in result.output and "port" in result.output
            assert "accepted" not in result.output
            result = runner.invoke(cli, ACCEPTED_USE, env={"DELIVERY_PORT": None})
            assert result.exit_code == 0, result.output
            assert result.output.startswith("accepted False ")
            empty_arg = runner.invoke(
                make_cli(port_type=str), ENVIRONMENT_USE + ["--port", ""],
                env={"DELIVERY_PORT": None},
            )
            assert empty_arg.exit_code == 2, empty_arg.output
            assert "color" in empty_arg.output and "port" in empty_arg.output
            assert "accepted" not in empty_arg.output

        def test_relationship_honors_sources():
            cli = make_cli()
            runner = CliRunner()
            result = runner.invoke(cli, ENVIRONMENT_USE, env={"DELIVERY_PORT": "0"})
            assert result.exit_code == 2, result.output
            empty_env = runner.invoke(make_cli(port_type=str), ENVIRONMENT_USE, env={"DELIVERY_PORT": ""})
            assert empty_env.exit_code == 0, empty_env.output
            assert empty_env.output == "accepted False 0\n"
            fallback = runner.invoke(
                cli, [], env={"DELIVERY_PORT": None}, default_map={"port": 41, "color": True},
            )
            assert fallback.exit_code == 0, fallback.output
            assert fallback.output == "accepted True 41\n"

        def test_relationship_keeps_help_eager():
            cli = make_cli()
            result = CliRunner().invoke(cli, FIRST_USE + ["--help"], env={"DELIVERY_PORT": None})
            assert result.exit_code == 0, result.output
            assert "Usage:" in result.output and "accepted" not in result.output
            ctx = cli.make_context("deploy", FIRST_USE, resilient_parsing=True)
            assert ctx.resilient_parsing

        def test_relationship_rejects_bad_declarations():
            with pytest.raises(ValueError):
                make_cli((RELATION, "color", "missing"))
            with pytest.raises(ValueError):
                make_cli((RELATION, "color", "color"))
    ''')
    for token, value in (
        ("RELATION", relation), ("FIRST_USE", first_use), ("ACCEPTED_USE", accepted_use),
        ("ENVIRONMENT_USE", environment_use),
    ):
        feature_tests = feature_tests.replace(token, repr(value))
    return Recipe(
        id="option-relationships",
        title="Enforce relationships between options",
        summary="Define which explicit input combinations a command can accept.",
        instruction=dedent(f'''
            # Enforce relationships between options

            A deployment command needs a declarative rule relating its inputs before the command callback runs.

            1. Add a keyword-only option_relationships argument to click.Command, defaulting to an empty sequence. Accept a sequence of (rule, option_name, option_name, ...) tuples where rule is {relation} and there are at least two distinct option names in params. Names are internal names such as output_file, independent of flag spelling. Invalid rules or member names raise ValueError during construction.
            2. For each declared relationship, {formal}. An option is present if Click resolves its source to COMMANDLINE or ENVIRONMENT, even if its value is false, empty, or zero. A literal empty string passed as a command-line argument counts as present. A raw empty environment variable remains unset under Click's existing resolution rules. Defaults, default-map values, and prompt results do not count toward presence.
            3. Report a Click usage error identifying the affected option names. Do not invoke the command callback on violations.
            4. Preserve eager help and skip the relationship check during resilient parsing, used for actions such as completion. Commands with no relationships retain current behavior.

            Use Click's existing parameter-source tracking. No new dependencies are needed.
        ''').strip() + "\n",
        feature_tests=feature_tests,
        feature_ids=(
            "test_relationship_rejects_selected_values", "test_relationship_honors_sources",
            "test_relationship_keeps_help_eager", "test_relationship_rejects_bad_declarations",
        ),
        regressions=(
            "tests/test_commands.py::test_help_param_priority",
            "tests/test_commands.py::test_default_maps",
            "tests/test_options.py::test_counting",
            "tests/test_options.py::test_multiple_envvar",
            "tests/test_options.py::test_callback_validates_prompt",
        ),
        changes={CORE: gold},
        mutants=(
            Mutant(
                id="truthiness-as-presence", label="Treat false and zero input as absent",
                test_id="test_relationship_rejects_selected_values", changes={CORE: truthy},
            ),
            Mutant(
                id="ignore-environment-source", label="Ignore explicit environment values",
                test_id="test_relationship_honors_sources", changes={CORE: ignored},
            ),
        ),
        variation=f"Presence rule uses {relation}",
    )


def _aliases_recipe(source: str, discoverable: bool) -> Recipe:
    group_start = source.index("class Group(Command):\n")
    group_end = source.index("class _MultiCommand(Group", group_start)
    group = source[group_start:group_end]
    group = replace_once(
        group, "        self.commands = commands\n",
        "        self.commands = commands\n        self._command_aliases: dict[str, str] = {}\n",
    )
    add_tail = "        _check_nested_chain(self, name, cmd, register=True)\n        self.commands[name] = cmd\n"
    group = replace_once(
        group, add_tail,
        "        if name in self._command_aliases:\n"
        '            raise ValueError(f"Command name {name!r} is already an alias.")\n'
        + add_tail + "\n" + _method('''
            def add_command_alias(self, alias: str, command_name: str) -> None:
                """Register an alternate spelling for an existing command name."""
                if not alias or alias in self.commands or alias in self._command_aliases:
                    raise ValueError(f"Invalid or already registered alias {alias!r}.")
                if command_name not in self.commands:
                    raise ValueError(f"Unknown canonical command {command_name!r}.")

                self._command_aliases[alias] = command_name
        '''),
    )
    group = replace_once(
        group,
        "        return self.commands.get(cmd_name)\n",
        "        return self.commands.get(self._command_aliases.get(cmd_name, cmd_name))\n",
    )
    canonical = "        return cmd_name if cmd else None, cmd, args[1:]\n"
    canonicalized = (
        "        canonical_name = self._command_aliases.get(cmd_name, cmd_name)\n"
        "        return canonical_name if cmd else None, cmd, args[1:]\n"
    )
    group = replace_once(group, canonical, canonicalized)
    only_canonical = "        return sorted(self.commands)\n"
    include_aliases = (
        "        names = set(self.commands)\n"
        "        names.update(\n"
        "            alias for alias, name in self._command_aliases.items() if name in self.commands\n"
        "        )\n"
        "        return sorted(names)\n"
    )
    if discoverable:
        group = replace_once(group, only_canonical, include_aliases)
    gold = source[:group_start] + group + source[group_end:]
    alias_context = replace_once(gold, canonicalized, canonical)
    visibility = (
        replace_once(gold, include_aliases, only_canonical) if discoverable
        else replace_once(gold, only_canonical, include_aliases)
    )
    expectation = "in" if discoverable else "not in"
    feature_tests = _tests(r'''
        from click.shell_completion import ShellComplete

        def make_cli():
            @click.group()
            @click.pass_context
            def cli(ctx):
                click.echo(ctx.invoked_subcommand)

            @click.command("internal", help="Send a parcel")
            @click.option("--zone", default="fallback")
            @click.pass_context
            def send(ctx, zone):
                click.echo(f"{ctx.info_name}:{zone}")

            cli.add_command(send, "dispatch")
            cli.add_command_alias("ship", "dispatch")
            return cli

        def test_alias_uses_registration_context():
            cli = make_cli()
            result = CliRunner().invoke(
                cli, ["ship"], default_map={"dispatch": {"zone": "north"}},
            )
            assert result.exit_code == 0, result.output
            assert result.output == "dispatch\ndispatch:north\n"
            target_help = CliRunner().invoke(cli, ["ship", "--help"])
            assert "Usage: cli dispatch" in target_help.output

        def test_alias_respects_discoverability():
            cli = make_cli()
            cli.add_command(click.Command("private", hidden=True))
            cli.add_command_alias("secret", "private")
            output = CliRunner().invoke(cli, ["--help"]).output
            assert "dispatch" in output
            assert "ship" EXPECTATION output
            assert "private" not in output and "secret" not in output
            completer = ShellComplete(cli, {}, "cli", "_CLICK_COMPLETE")
            names = [item.value for item in completer.get_completions([], "")]
            assert "dispatch" in names and "ship" EXPECTATION names
            assert "private" not in names and "secret" not in names

        def test_alias_rejects_collisions():
            cli = make_cli()
            for alias, target in [
                ("dispatch", "dispatch"), ("ship", "dispatch"), ("", "dispatch"),
                ("send", "missing"), ("send", "ship"),
            ]:
                with pytest.raises(ValueError):
                    cli.add_command_alias(alias, target)
            with pytest.raises(ValueError):
                cli.add_command(click.Command("ship"))
            result = CliRunner().invoke(cli, ["ship"])
            assert result.exit_code == 0
    ''').replace("EXPECTATION", expectation)
    discovery = (
        "Include aliases for visible commands in the group help and shell completion, in the usual sorted order."
        if discoverable else
        "Keep aliases invocation-only. Group help and shell completion display canonical names only."
    )
    return Recipe(
        id="command-aliases",
        title="Register first-class command aliases",
        summary="Support shorter command spellings while preserving canonical invocation context.",
        instruction=dedent(f'''
            # Register first-class command aliases

            CLI maintainers need to support alternate command spelling without changing the effective command identity.

            1. Add Group.add_command_alias(alias: str, command_name: str). The target is a command already registered directly on this group under command_name, not the target's Command.name or another alias. After registration, calling the alias must execute the same command as calling its canonical name.
            2. Preserve the canonical registration name in the parent invoked_subcommand, the child info_name, the usage line for the child, and lookup in default_map. This applies even when the canonical registration differs from Command.name.
            3. Reject empty aliases, duplicates, aliases colliding with direct names, and unknown or alias targets with ValueError. Registering a normal command under a previously registered alias also raises ValueError without breaking the alias. Preserve normal registration where there is no alias collision.
            4. {discovery} Hidden commands stay hidden under every spelling. Existing commands and groups without aliases continue to work as before.

            No new dependencies are needed.
        ''').strip() + "\n",
        feature_tests=feature_tests,
        feature_ids=(
            "test_alias_uses_registration_context", "test_alias_respects_discoverability",
            "test_alias_rejects_collisions",
        ),
        regressions=(
            "tests/test_commands.py::test_group_add_command_name",
            "tests/test_commands.py::test_default_maps",
            "tests/test_commands.py::test_invoked_subcommand",
            "tests/test_commands.py::test_aliased_command_canonical_name",
            "tests/test_shell_completion.py::test_group",
        ),
        changes={CORE: gold},
        mutants=(
            Mutant(
                id="alias-as-context-name", label="Invoke the right command under the wrong context name",
                test_id="test_alias_uses_registration_context", changes={CORE: alias_context},
            ),
            Mutant(
                id="wrong-alias-visibility", label="Reverse the discovery policy",
                test_id="test_alias_respects_discoverability", changes={CORE: visibility},
            ),
        ),
        variation="Visible aliases in help and completion" if discoverable else "Invocation-only aliases",
    )


def build_recipes(baseline: Path, seed: int) -> list[Recipe]:
    """Generate behavior variants from a clean Click baseline and a deterministic seed."""
    source = (baseline / CORE).read_text(encoding="utf-8")
    variant = Random(f"click-cli:{seed}")
    return [
        _help_recipe(source, alphabetical=variant.choice((True, False))),
        _relationship_recipe(source, exclusive=variant.choice((True, False))),
        _aliases_recipe(source, discoverable=variant.choice((True, False))),
    ]
