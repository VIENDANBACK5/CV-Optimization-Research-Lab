# Extracted: 2602.14690.pdf

## Page 1

Harness Engineering for Agentic AI Coding Tools:
                   An Exploratory Study

                 Matthias Galster         Seyedmoein Mohsenimofidi                Jai Lal Lulla
                    University of Bamberg                Heidelberg University           Singapore Management University
                   Bamberg, Germany                   Heidelberg, Germany                  Singapore, Singapore
                     mgalster@ieee.org            s.mohsenimofidi@uni-heidelberg.de       jailal.l.2025@phdcs.smu.edu.sg

        Muhammad Auwal Abubakar         Christoph Treude                Sebastian Baltes
                    University of Bamberg          Singapore Management University           Heidelberg University
                   Bamberg, Germany                   Singapore, Singapore                  Heidelberg, Germany
              muhammad.abubakar@uni-              ctreude@smu.edu.sg            sebastian.baltes@uni-heidelberg.de
                       bamberg.de2026   Abstract                                        1  Introduction

          Agentic AI coding tools increasingly automate software develop-      Agentic AI coding tools based on large language models (LLMs) [28,
         ment tasks. Developers can configure these tools through versioned       30], automate time-consuming and repetitive tasks, such as generat-Jun
            repository-level artifacts such as Markdown and JSON files. The      ing and editing code, tests, and documentation. Unlike purely reac-
30    emergingbroadeningtermthe focusharnessfromengineeringa model’s contextextendstocontextthe fullengineering,set of mech-       tivefinedconversationalobjectives [3] assistants,by autonomouslythese toolsinteractingproactivelywithaccomplishdevelopmentde-
          anisms configured around it. We present a systematic analysis of      environments, project artifacts, external data, and command-line
           configuration mechanisms for agentic AI coding tools, covering       tools with reduced human interaction [32]. Certain functionality
          Claude Code, GitHub Copilot, Cursor, Gemini, and Codex. We iden-     can be delegated to other tools and agents. An agent is a goal-
              tify eight configuration mechanisms spanning from static context       directed component that interprets a user goal, decomposes it into
            to executable and external integrations and, in an empirical study       substeps, selects and executes tools, and iteratively adjusts its plan[cs.SE]    of 2,853 GitHub repositories, examine whether and how they are       in an agent loop. Tools are deterministic capabilities with a specific,
           adopted, with a detailed analysis of Context Files, Skills, and Sub-     bounded function (e.g., a Bash tool to run shell commands1), in-
          agents. First, Context Files dominate the configuration landscape     voked by the underlying model in an agent loop. We distinguish
          and are often the sole mechanism in a repository, with AGENTS.md      such fine-grained tools from broader agentic AI (coding) tools such
          emerging as an interoperable standard across tools. Second, few      as Claude Code or OpenAI Codex.
            repositories adopt advanced mechanisms such as Skills and Sub-           Initially, these tools implemented one central agent loop steered
          agents. Skills predominantly rely on static instructions rather     by a foundation model. Conversational tools such as GitHub Copi-
          than executable scripts. Third, distinct configuration practices are       lot and Cursor soon offered similar capabilities via an agent mode.
          forming around different tools, with Claude Code users employing     More recently, tool vendors introduced extension and configura-
           the broadest range of mechanisms. These findings establish an em-      tion mechanisms to customize tool behavior, one of which allows
             pirical baseline for understanding harness engineering, suggest that      developers to define their own subagents that operate in parallel
          AGENTS.md serves as a natural starting point, and motivate longitu-      to the central agent loop, in their own context.
            dinal and experimental research on how configuration strategies      We use context to denote the complete input to a single model
           evolve and affect agent performance.                                            call. The software layers around the model(s) that drive the agent
                                                                           loop (i.e., the agent harness2) assemble this context for each call,
      CCS Concepts                                               expose tool schemas, and manage turn-by-turn state. Context engi-
                                                                                   neering [18] is the practice of designing the context that the harnessarXiv:2602.14690v5     • Software and its engineering;
                                                                             assembles at runtime. Through various configuration mechanisms,
       Keywords                                                       developers customize the harness for a given project, and thereby
                                                                               the context the model sees on each call. This customization of the
           Software Engineering, Generative AI, AI Agents, Configuration                                                                                harness, not only the context, is harness engineering.3
                                                      We define a configuration mechanism as a means for developers
              ∗This article is an extended version of Configuring Agentic AI Coding Tools: An Ex-                                                                                     to tailor tool and agent behavior to a project or workflow (e.g., con-
               ploratory Study, published at AIware 2026 [10].
                                                                                         text files or dedicated subagent definitions). A configuration artifact
                                                                                                          is a tangible instance of a mechanism: either a single configuration
                                                                                                              file (e.g., CLAUDE.md, or one subagent file such as .claude/agents/
              This work is licensed under a Creative Commons Attribution 4.0 International License.     reviewer.md) or a directory bundling several configuration files
             AIware ’26, Montreal, QC, Canada
         © 2026 Copyright held by the owner/author(s).                                             1https://code.claude.com/docs/en/tools-reference
         ACM ISBN 979-8-4007-2601-9/2026/07                                                   2https://magazine.sebastianraschka.com/p/components-of-a-coding-agent
               https://doi.org/10.1145/3805760.3814887                                                   3https://martinfowler.com/articles/harness-engineering.html

## Page 2

AIware ’26, July 6–7, 2026, Montreal, QC, Canada                                                                                                             Galster et al.



            6th Nov 2025               11th Nov 2025                                            18th Jan 2026                                                     2nd Feb 2026           Context:    2,586 repos        2nd Feb 2026
                                                                                                                                                                                  Settings:     290 repos
                                                                                                                                                                         Rules:       238 repos
   Filtered          sample                   of 37,249                                                                                                                                                                                                                   Store                                                                                                                                                                                                      snapshot                                                                                                                                                                                                                                         of                                                                                      Label                                                                   README                                                                                                                                   files to                                                                                                                                                             Other:                                                                                                                                                     208                                                                                                                                                                         repos                                            Filter                                      out                                          repos                                                                                                  32,564                                                                                                                        repositories                                                                                                                       with                                                                                                                                                                           RQ2                                                                                                                                          Clone                                                                                                                                                    repos                                                                                                                                         and                                                                                                                                                            scan                                                                                                                                                                                                                                                                                                  all                                                                                                                                                                                                           detected                                                                                                                                                                                                                                                                                                 files                                                                                                                   filter                                                                                     out                                                                                          repos  actively         maintained                   GitHub                                                36,184                                                               repositories                                                                   with                                  with                                       non-English                                                                                                                                 Commands:                                                                                                                                                     169                                                                                                                                                                         repos                                                                             README                                                                                                                                                     files indicating                                                                                                                                                                           RQ3                                                                                                                                                              default                                                                                                                                                 branch                                                                                                                                                                                       for                                                                                                                                                                               AI                                                                                                                                                                                 and                                                                                                                                                                                                             corresponding                                                                               not                                                                               used                                                                                                       for                                                                                           engineered                         README                                                            files.     repositories               used                         for                                                        English                                            README files.                                                                                                                                                                                                                     Skills:                                                                                                                                                     158                                                                                                                                                                         repos                                                                                                engineered                                                                                                              software                                                                                                                                       projects.                                                                                                                                                            configuration                                                                                                                                                                                                                              files.                                                                                                                                                                                                 metadata.                                                                                 software                                                                                                       projects.    software            development.                                                                                                                                                           Subagents:                                                                                                                                                     131                                                                                                                                                                         repos
                                                      Excluded 60 repos without                               Excluded 1,416 repos labeled                         MCP:         75 repos
                                                 and 994 repos with non-                                   as non-engineered projects                              Hooks:       42 repos
                                                             English README; 11 repos                             and 2,204 labeled as unsure.           RQ1                    ∪2,853 repos
                                                    were unavailable.                                                                      Detection heuristics
                                                                                                                                       based on directories          Excluded 24 archived or
                                                                                                                                and file names.               deactivated repositories.


                                           Figure 1: Data collection process.


that together define one artifact (e.g., a skill whose directory con-      processing, and management techniques for LLMs, while practi-
tains SKILL.md alongside scripts, references, and assets). Context       tioner accounts demonstrate how structuring project-specific con-
files such as AGENTS.md or CLAUDE.md act as “READMEs for agents”      text improves agent effectiveness in complex codebases [13, 26].
with context-specific information about build commands, coding      In a recent review of LLM agents, Zhou et al. [36] traced a pro-
conventions, and rules for CI/CD pipelines [19, 21]. These configu-      gression from model weights to context to the harness, naming
ration artifacts can be version-controlled, making them inspectable      the last step harness engineering. Empirical work has mainly fo-
and collaboratively maintainable. With the increased availability      cused on repository-maintained context files, such as AGENTS.md.
and diversity of agentic tools, the number of available configuration      Mohsenimofidi et al. [19] showed that repository-level context
mechanisms and related artifacts has increased.                            files describe project architecture, build commands, and contribu-
  To understand which configuration mechanisms agentic tools      tion conventions; Chatlatanagulchai et al. [6] additionally found
offer and how they are used in open-source software (OSS), we       that they are actively maintained through small frequent changes.
address the following research questions:                         Santos et al. [25] analyzed 328 CLAUDE.md files from Claude Code
 RQ1 What configuration mechanisms do agentic coding tools offer?       projects and found that architectural concerns dominate, followed
 RQ2 Which mechanisms are adopted in OSS repositories?           by development guidelines, project overviews, and testing.
                                                          Beyond structural characterization, Lulla et al. [16] ran a con-
 RQ3 How are configuration mechanisms adopted?
                                                                              trolled study with and without an AGENTS.md file, reporting lower
  We restrict our scope to configuration mechanisms whose arti-     runtime and token consumption at comparable task completion.
facts are consumed by agentic tools and are repository-versioned.      Villamizar et al. [31] argued that prompts should be treated as soft-
  With this paper, we provide the following contributions: (1)     ware engineering artifacts and outlined a research agenda for their
We systematically document eight configuration mechanisms:      evolution, reuse, and governance. Q. Zhang et al. [34] proposed a
Context Files, Skills, Subagents, Commands, Rules, Settings,     framework treating contexts as evolving instructions, addressing
Hooks, and MCP servers. We identified these from the documenta-      brevity bias and context collapse through incremental updates.
tion of Claude Code, GitHub Copilot, Cursor CLI, Gemini CLI, and        Other work formalizes context as a programmable abstraction.
Codex CLI. Some mechanisms are available in all tools; others are       Y. Zhang et al. [35] introduced Monadic Context Engineering, mod-
specific to particular tools. (2) We analyzed the adoption of these      eling context construction and transformation through monadic
configuration mechanisms in 2,853 GitHub repositories. Context      composition. McMillan [17] evaluated structured file-native con-
Files (Markdown files that provide contextual project information)       text schemas and found that a multi-file organization and retrieval
dominated and are often the sole configuration mechanism. Claude      strategy affects agent accuracy more than the choice of serializa-
Code users apply the broadest range of configuration mechanisms.      tion format. Ye et al. [33] proposed Meta Context Engineering, a
(3) We analyzed the adoption of Context Files, Skills, and     framework in which agentic skills and context artifacts co-evolve
Subagents in more detail. Three Context File formats showed       via evolutionary search. Jiang and Nam [14] explored Cursor rules
the most dynamic development, with AGENTS.md emerging as a     and developed a taxonomy of their content.
standard. Although Skills and Subagents can be defined for a wide        Robbes et al. [22] measured coding-agent adoption on GitHub
range of purposes, most repositories that adopt them define only      through file-, commit-, and pull-request-level heuristics in 128,018
one or two artifacts. Moreover, to extend agent behavior, Skills       repositories. Their categorization distinguishes structured configu-
primarily rely on static resources rather than executable scripts.       ration files (such as YAML) from natural-language rules and guidance
                                                                                            files (including CLAUDE.md and AGENTS.md). This is a coarser split
                                                                 than our eight-mechanism taxonomy. Their sample applies activity
2  Related Work                                       and size thresholds without an engineered-project classification
Prior work on context engineering has focused on single artifact       step, and their analysis centers on adoption rates and AI-assisted
types in isolation, without systematic examination of the broader     commit characteristics rather than on the internal structure and
configuration mechanisms. Context engineering builds on earlier      co-occurrence of configuration mechanisms.
prompt engineering techniques [9, 24] but broadens the scope from        However, no prior work maps configuration mechanisms across
individual prompts to the systematic design of all information       tools or studies their adoption patterns across repositories. We
provided to the model. Mei et al. [18] surveyed context retrieval,      provide this cross-tool perspective.

## Page 3

Harness Engineering for Agentic AI Coding Tools                                                                 AIware ’26, July 6–7, 2026, Montreal, QC, Canada



            Agentic AI Tool Usage by Programming Language (n = 2,853)                                          Configuration Mechanisms per Agentic AI Tool (n = 2,853)
                                                                                           50                                                                                                               100
  TypeScript    (27.8%)360       (24.5%)234       (22.9%)113       (46.2%)151       (18.9%)33       (25.0%)1                                  Context Files     (94.3%)1,223        (98.6%)944         (61.5%)201         (62.3%)109        (100.0%)4

                                                                                           40                                   Skills     (9.6%)124          (6.4%)61          (9.5%)31          (5.1%)9         (100.0%)4               80     Python    (18.0%)234       (14.5%)139       (16.2%)80       (15.6%)51       (17.7%)31        (0.0%)0

                                                                                                        Subagents     (6.8%)88          (6.6%)63          (8.0%)26          (7.4%)13          (0.0%)(0.0%)00
       Go    (17.3%)224       (10.0%)96       (16.0%)79       (13.1%)43       (23.4%)41        (0.0%)0              30
                                                                                                                                                                                                            60
                                                                                      Commands     (11.3%)147          (2.2%)21         (19.0%)62          (8.6%)15         (25.0%)1
      C#    (4.8%)62       (15.4%)147       (6.1%)30        (2.8%)9         (3.4%)6         (0.0%)0              20
                                                                                                                       Rules     (7.9%)103          (3.2%)31         (72.8%)238          (6.9%)12          (0.0%)(0.0%)00
        Java    (6.7%)87       (10.0%)96        (7.3%)36        (1.8%)6         (8.0%)14       (25.0%)1                                                                                                                               40
                                                                                           10                          Settings     (15.7%)203          (4.4%)42         (11.0%)36         (62.3%)109          (0.0%)(0.0%)00
      Other    (25.4%)330       (25.6%)245       (31.4%)155       (20.5%)67       (28.6%)50       (50.0%)2
                                                                                                        Hooks     (3.2%)42          (0.9%)9           (3.1%)10          (1.1%)2           (0.0%)(0.0%)00               20                                                                                           0
              Claude     Copilot  AGENTS.md   Cursor     Gemini     Codex
             (n=1,297)   (n=957)   (n=493)   (n=327)   (n=175)     (n=4)
                                                                                          MCP     (4.5%)59          (2.3%)22         (11.6%)38          (8.0%)14         (25.0%)1

                                                                                                                        Claude                                                                                                                                                         Copilot                                                                                                                                                         Cursor                                                                                                                                                         Gemini      CodexFigure 2: Adoption of agentic tools per programming lan-                         (n=1,297)                                                                 0                                                                                                                                (n=957)                                                                                                                                            (n=327)                                                                                                                                                        (n=175)                                                                                                                                                                          (n=4)
guage; AGENTS.md denotes repositories using only that file
with no tool-specific configuration. Percentages relative to
                                                            Figure 3: Usage of configuration mechanisms across agen-
repository count per tool. Column totals can exceed the over-
                                                                            tic tools. Repositories using only AGENTS.md without tool-all repository count (multiple tools per repository).
                                                                     specific configuration are excluded. Percentages relative to
                                                                repository count per tool. Column totals can exceed the over-
                                                                             all repository count (multiple tools per repository).

3  Data Collection and Analysis
We collected OSS projects hosted on GitHub, selecting repositories        For the remaining 36,184 repositories, we used a classification
belonging to “engineered” software projects [20] using an updated      pipeline to determine, based on README content, whether each
version of a selection approach from prior work [19]. The repository       project qualifies as “engineered”, that is, it shows clear evidence of
selection started with the SEART GitHub search tool [8, 27]. We      software engineering practices [20]. We operationalized this, among
applied several filters, each addressing a specific sampling risk [15].      other criteria, as having a clear project purpose and documenting
We selected non-fork repositories with at least two contributors       practices such as building, testing, and maintenance. We used the
and a license, because forks duplicate codebases, the presence of a     OpenAI GPT-5.2 model for classification. Our supplementary mate-
license signals the author’s intent that the project be reused, and        rial includes the complete prompt, which we iteratively developed
single-contributor projects often represent personal experiments     and tested on subsets of the sample, and the model configuration
rather than collaborative software. The creation cutoffof 1 Janu-     (we used the OpenAI defaults) [11]. The pipeline labeled 32,564
ary 2024 ensures that each repository predates the broad availability       repositories as engineered and excluded the remaining 3,620 (1,416
of agentic AI coding tools by more than a year, so detected con-       classified as non-engineered, 2,204 ‘unsure’). We spot-checked ran-
figuration mechanisms represent additions to established projects     domly selected repositories from each category during prompt
rather than greenfield experiments built around the tools. The ac-     development and for the final sample. We then cloned the remain-
tivity cutoffof commits since 1 June 2025 removes dormant projects      ing 32,564 repositories and applied heuristics based on file names
and keeps repositories that were actively maintained during the     and file paths to detect the usage of AI coding tools and config-
period when agentic tools became widely available. We excluded      uration mechanisms (see Table 1). These heuristics are based on
archived, disabled, or locked repositories for the same reason. We      the answers to RQ1 and are briefly discussed in Section 4. This
applied a licensing filter that retained only OSI-approved software       resulted in 2,853 repositories that use one or more AI coding tools;
licenses and a popularity-based language filter, selecting the ten      three repositories contained only empty configuration artifacts and
most common primary languages (Python, TypeScript, JavaScript,     were excluded. Our data collection and analysis scripts and the
Go, Java, C++, Rust, PHP, C#, and C). We further excluded reposi-     analyzed data are available online [11].
tories with fewer than 271 commits or fewer than 7 watchers, the
                                               4  Configuration Mechanisms (RQ1)
median values of the sampling frame following Mohsenimofidi
et al. [19], filtering out low-activity or poorly-followed repositories.    We selected five agentic AI coding tools (Table 2) based on the 2025
These filters resulted in a sample of 37,249 repositories.               Stack Overflow Developer Survey [29]: the four most popular AI tools
   Figure 1 outlines the data collection pipeline for this sample.     among the surveyed developers, with Codex substituting for Chat-
We cloned the repositories and searched their default branch for a    GPT (the agentic tool from the same vendor), plus Cursor, which
README file, excluding 11 that became unavailable and 60 without      has recently been studied in software engineering research [12, 14].
such a file. We then used the lingua-language-detector Python     Our study focuses on the CLI-based agentic interfaces that first
library to detect each file’s language, excluding 994 repositories      appeared in 2025, although prior non-agentic versions exist for
with non-English README files.                               some tools. One author systematically reviewed each tool’s online

## Page 4

AIware ’26, July 6–7, 2026, Montreal, QC, Canada                                                                                                             Galster et al.

Table 1: Overview of repository-level configuration mechanisms across agentic AI coding tools. Each cell lists the repository
file(s) or directory implementing that mechanism; “–” indicates that the mechanism was not available when we checked.


  Mechanism     Description             Claude            Copilot                Codex              Cursor            Gemini

  Context Files   Markdown file loaded into   CLAUDE.md         .github/ {                 AGENTS.md,            AGENTS.md, .         GEMINI.md
                    the context each session.                       copilot-                  AGENTS.override.     cursorrules𝑐
                                                             instructions.md |          md
                                                             instructions/*.md }𝑎
  Settings       JSON/TOML config for      .claude/           –𝑏                        .codex/ config.      .cursor/ cli.json   .gemini/{
                       project-level tool behavior.   settings                                    toml                                     settings.json |
                                          (local)?.json                                                                        config.yaml }

   Skills           Reusable knowledge and     .claude/skills/   .github/skills/           .codex/skills/       .cursor/skills/     .gemini/skills/
                    invocable workflows.

  Subagents       Specialized agents that      .claude/agents/   .github/agents/          –                    .cursor/agents/    –
                    operate in parallel to the
                      central agent loop, in their
               own context.

  Commands       User-triggered shortcuts     .claude/         –                      –                    .cursor/            .gemini/
                      for predefined prompts.     commands/                                                        commands/           commands/

  Hooks            Scripts executed at specific   .claude/          .github/hooks/*.json     –                    .cursor/ hooks.     .gemini/
                    agent lifecycle points.       settings.json                                                    json                settings.json

  Rules            System-level instructions    –                –                         .codex/rules/        .cursor/rules/     –
                      to control agent behavior.
  MCP             External tool or data        .mcp.json          –𝑏                        .codex/ config.      .cursor/ mcp.json   .gemini/
                    connections via the Model                                               toml                                     settings.json
                   Context Protocol.
           𝑎Copilot also supports CLAUDE.md, AGENTS.md, and GEMINI.md; 𝑏Configured via the GitHub web UI, not via files in the project repository;
                                       𝑐Cursor deprecated .cursorrules and now suggests using AGENTS.md instead.


Table 2: Release dates of agentic AI coding tools and reposi-                                                               without tool-specific artifacts are tracked separately (see Table 2,
tories (𝑛= 2, 853; one repository can use multiple tools).          footnote 𝑑). Note that for Copilot, Cursor, and Gemini, certain de-
                                                                      tected files apply to both conversational and agentic workflows.
    Agentic Tool    Release (Month/Year)              #Repositories        Our documentation of the mechanisms and detection heuristics
    Claude Code      02/2025 (CLI & agents since release)              1,297          (with links to the relevant tool documentation) and the Python
                      10/2021 (Release)                                          scripts that implement our matching strategy are part of the sup-
    GitHub Copilot   02/2025 (Copilot Agent Mode)                   957         plementary material [11].
                      09/2025 (Copilot CLI)
    AGENTS.md𝑑      05/2025 (Adoption in Codex)                     493         RQ1 (Summary):
                      08/2025 (Specification [2])
                      03/2023 (Release)                                    • We identified eight configuration mechanisms spanning
    Cursor CLI                                                     327
                      06/2025 (Cursor Agents)                                  from static context (e.g., Context Files) to executable and
                      08/2025 (Cursor CLI)                                           external integrations (e.g., Skills, MCP). Two mechanisms
    Gemini CLI       02/2024 (Release)                               175             (Context Files and Skills) are supported by all five tools.
                      05/2025                            (Gemini                                  Agent                                     Mode)                            • Despite this convergence, no single tool implements all                      06/2025                            (Gemini                                      CLI)
                                                                             eight mechanisms.
    Codex CLI        04/2025 (CLI & agents since release)                4
  𝑑Repositories using AGENTS.md without any tool-specific configuration artifact.
                                               5  Adoption of Configuration Mechanisms (RQ2)

                                                        To understand how developers adopt configuration mechanisms
                                                                       in agentic AI coding  tools, we analyzed the presence anddocumentation, documenting configuration mechanisms together
                                                                 co-occurrence of configuration artifacts across repositories.with repository-level files and directories that indicate their usage.
Two other authors then cross-checked the extracted mechanisms
                                                         5.1  Characterization of Repositories in Dataset
and the heuristics developed to detect them, and all three authors
discussed and reconciled the results.                               Before analyzing adoption, we characterize the 2,853 repositories
   Table 1 summarizes these heuristics. For example, a .claude       in our dataset to contextualize the subsequent analysis. Of the 2,853
directory or a CLAUDE.md file indicates Claude Code usage; a .      repositories, 2,015 (70.6%) adopted a single tool, while 295 (10.3%)
claude/agents/ directory with Markdown files indicates Sub-      configured two tools, and 50 (1.8%) configured three or more.
agents. AGENTS.md is a special case: as a tool-agnostic standard, it    An additional 493 repositories (17.3%) used AGENTS.md as a tool-
is supported by multiple tools, so repositories using only AGENTS.md      agnostic standard without any tool-specific configuration artifact;

## Page 5

Harness Engineering for Agentic AI Coding Tools                                                                 AIware ’26, July 6–7, 2026, Montreal, QC, Canada

these are shown separately in the analysis (see Table 2, footnote 𝑑).      in combination. Context Files and Rules co-occur less often than
Among repositories with multiple tools, Claude appeared most      independence would predict (Cramér’s 𝑉= 0.41; 122 observed vs.
frequently with others. The most common combination was Claude      216 expected). This under-representation can be attributed to how
and Copilot (𝑛= 167), followed by Claude and Cursor (𝑛= 144),      the mechanisms are defined and which tools first introduced them.
Claude and Gemini (𝑛= 52), and Copilot and Cursor (𝑛= 49).      Overall, configuration mechanism adoption is characterized by re-
Notably, 44.0% of Cursor repositories also configured Claude.      curring combinations rather than uniform usage, shaped by which
The dominance of single-tool repositories limits the potential     mechanisms each tool supports (e.g., Claude, the dominating tool,
for multi-tool confounding in our tool-specific analyses. In our      does not support Rules). The full co-occurrence matrix is available
initial sample, the top five primary programming languages per      in the supplementary material.
repository (𝑛= 36, 184) were Python (8,133; 22.5%); TypeScript
(4,999; 13.8%); Java (3,813; 10.5%); Go (3,786; 10.5%); and JavaScript       5.2.2  Adoption of Configuration Mechanisms over Time. Figure 4
(3,709; 10.3%). Interestingly, this order is slightly different for     shows the adoption of individual Context File artifacts, Skills,
repositories that use agentic coding tools (𝑛= 2, 853, see Figure 2)     and Subagents over time. Context Files  (e.g., CLAUDE.md,
where TypeScript and Go were more prominent and C# replaces     AGENTS.md) clearly dominate and have increased continuously,
JavaScript in the top five: TypeScript (736, 25.8%); Python (479,     while Skills and Subagents experienced comparatively slow
16.8%); Go (420, 14.7%); C# (228, 8.0%); Java (223, 7.8%).              growth. .cursorrules and copilot-instructions.md started
   TypeScript was the most common primary language for repos-     being introduced in 2024, although Cursor and Copilot were
itories using Claude, Copilot, and Cursor. Usage in Java and C#       originally released in 2023 and 2021, respectively; their agentic
repositories was lower for all tools but Copilot. As shown in Table 3,       capabilities were only introduced in 2025 (see Table 2). The
which compares each tool’s adopting repositories against the com-     adoption of Copilot instructions has increased since then.
plement of non-adopting repositories, repositories using Cursor
were younger than those using other tools. Excluding Codex (𝑛=4),      RQ2 (Summary):
repositories associated with Gemini had larger contributor counts        • Context Files are the dominant and often sole configu-
and commit volumes than those associated with other tools. Cursor                                                                               ration mechanism; other mechanisms are adopted less fre-
repositories were the largest by source code size (excluding Codex).                                                                               quently. Over time, this dominance has increased: Skills
AGENTS.md repositories tended to have fewer commits and smaller                                                                and Subagents have grown comparatively slowly.
size than the overall sample, suggesting that these repositories        • Adoption varies: Claude Code repositories use the broad-
adopted AGENTS.md as a lightweight, tool-agnostic starting point.                                                                                 est range of mechanisms, while Cursor repositories em-
                                                                        phasize Rules. Co-occurrence patterns are shaped by
5.2  Distribution of Configuration Mechanisms                                                               which mechanisms each tool supports.
Figure 3 shows the distribution of configuration mechanisms per        • Most repositories (70.6%) adopt a single tool, and multi-
tool. Context Files (e.g., CLAUDE.md, AGENTS.md) were the most             tool overlap is limited. An additional 17.3% use AGENTS.
frequently adopted mechanism, used by 61.5 to 100% of reposito-          md without any tool-specific configuration.
ries across all tools. Two tool-specific patterns stand out: 72.8%
of Cursor repositories adopt Rules, since Cursor was one of the
first to introduce this mechanism [14], and 62.3% of Gemini reposi-
tories use Settings. No other mechanism exceeds 20% adoption    6  Details of Configuration Mechanisms (RQ3)
for Claude, Copilot, Cursor, or Gemini; Codex (𝑛=4) is too small    We analyzed three mechanisms in detail: Context Files and Skills
to characterize reliably.                                          because they are supported by all tools, and Subagents because
  Most repositories included only a single Context File artifact,      they follow a similar format as Skills.
and the adoption of multiple non-context file mechanisms within
the same repository remained rare. These results suggest that most     6.1  Configuration Mechanism: Context Files
repositories rely on Context Files as their baseline configuration.
                                                      Context Files are Markdown files that provide machine-readable
5.2.1  Co-occurrence of Configuration Mechanisms. We quantified      context about a project. AGENTS.md, initially introduced by OpenAI,
pairwise associations between the adoption of configuration mech-      serves as an open tool-agnostic convention with growing cross-
anisms using Cramér’s 𝑉from chi-squared tests (28 comparisons,      tool support [19]. We identified 4,768 Context Files across 2,586
Benjamini–Hochberg corrected). Several configuration mechanisms      of the 2,853 repositories in our sample (90.6%). Most repositories
are frequently adopted together, and some of these associations can      include one or two such files (Figure 5).
be explained by shared configuration artifacts. For example, Set-       Of the 4,768 Context Files, CLAUDE.md is most common (1,640
tings and Hooks show a positive association (𝑉= 0.36), because        files, 34.4%), followed by AGENTS.md (1,508; 31.6%) and copilot-
hooks are usually defined in Settings files. Settings and Hooks     instructions.md (1,393; 29.2%). GEMINI.md (154 files, 3.2%) and
also both co-occur with Skills (𝑉= 0.15 and 𝑉= 0.24, respec-     .cursorrules (73 files, 1.5%) are rare (.cursorrules are now dep-
tively), which are defined and configured differently. Subagents      recated in favor of AGENTS.md and are distinct from Cursor’s Rules,
also show positive associations with multiple mechanisms, most      stored in .cursor/rules/). At the repository level, among the
strongly with Commands (𝑉= 0.23), Skills (𝑉= 0.15), and Hooks      2,586 repositories with Context Files, CLAUDE.md has the high-
(𝑉= 0.13). Other configuration mechanisms appear less frequently       est adoption rate at 45.9% (1,187 repos), followed by AGENTS.md

## Page 6

AIware ’26, July 6–7, 2026, Montreal, QC, Canada                                                                                                             Galster et al.


                              Cumulative Adoption of Selected AI Configuration Artifacts in Repositories (n = 2,629)
                1200       CLAUDE.md
                          AGENTS.md
                            GEMINI.md
                1000
                                   Copilot Instructions
                                   .cursorrules
                 800          Skills                                                                                            Repositories            Subagents

                 600                                              Unique

                 400
                                                                            Cumulative  200


                   0
                     2024 2024 2024 2024 2025 2025 2025 2025 2025 2025 2025 2025 2025 2025 2025 2025 2026 2026
                 Sep  Oct  Nov  Dec   Jan  Feb Mar  Apr  May   Jun   Jul  Aug  Sep  Oct  Nov  Dec   Jan  Feb
                                                                       Month


Figure 4: Cumulative adoption of selected configuration artifacts for agentic tools. Copilot Instructions comprise two Context
File artifact types (file: copilot-instructions.md, directory: instructions/*.md, see Table 1).



                                     Distribution of Context Files, Skills, and Subagents per Repository
                         70


                         65
                         40
                                                                                              Context Files (n=2,586)
                                                                                                                           Skills (n=158)                                                                                                                                             Repositories  30
                        of                                                                Subagents (n=131)

                         20
                                                                                                                      Percentage  10


                          0
                                  1        2        3        4        5        6        7      8+
                                             Number of Configuration Files per Repository

                                Figure 5: Configuration mechanism count per repository.


(39.5%; 1,021 repos) and copilot-instructions.md (36.0%; 930          (1) Direct pointer: Context Files include one line that ref-
repos). Context File adoption was uniformly high across lan-           erences files either via their filename (e.g., “AGENTS.md”,
guages (88.5–96.2%). CLAUDE.md was the most common Context          “@./AGENTS.md”),  imperative  statements   (e.g.,  “Read
File across languages, except for Java, C#, and C++, where copilot-          @AGENTS.md”),  or  a  Markdown  link   (e.g.,  “[anchor
instructions.md dominated.                                         text](AGENTS.md)”).
   Figure 6 shows the creation order of Context Files in repos-         (2) Short reference with context: Context Files provide 2–5 lines
itories with multiple types (single-type repositories are omitted).           of what to do with the referenced file, e.g., “Use instructions
CLAUDE.md was typically created first, with AGENTS.md commonly          from AGENTS.md to guide your work.”, “Always read AGENTS.
added afterward—likely because Claude Code is the most popular          md before answering”, or a Markdown header followed by one
agentic tool but does not yet support the emerging standard AGENTS.           of the above.
md [5]. Repositories that started with copilot-instructions.md          (3) Brief summary plus reference: Context Files include
often later added CLAUDE.md or AGENTS.md, despite Copilot sup-          a header, 1–2 sentences of context, and a reference to
porting all major Context File types, reinforcing their de facto           another file, e.g., “# AI Guidelines [...] **Read @AGENTS.md for
standard status.                                                        comprehensive guidelines.**”
   Finally, Context Files commonly reference each other (Fig-
                                               We found 497 reference pairs in our sample. CLAUDE.md had the
ure 7). We identified three types of references, where a source file
                                                            most outgoing references (344), predominantly pointing to AGENTS.
points to a target file rather than providing its own content:
                                                           md (301 times). Conversely, AGENTS.md received the most incoming

## Page 7

Harness Engineering for Agentic AI Coding Tools                                                                 AIware ’26, July 6–7, 2026, Montreal, QC, Canada


                                                Top 5 Creation Order Sequences (by date, n = 594 repositories)

                    {AGENTS.md,                                                                   142
                    CLAUDE.md}


                    CLAUDE.md                                                 102
               → AGENTS.md


                     AGENTS.md                          54
               → CLAUDE.md


                    Copilot Instructions                     43
               → CLAUDE.md


                    Copilot Instructions                     42
               → AGENTS.md



                              Other                                                                                                   211


                                  0          25          50          75         100         125         150         175         200
                                                            Number of Repositories


   Figure 6: Creation order of Context Files per repository. Curly braces indicate that files were added on the same day.


Table 3: Repository metadata by agentic tool. Cells show me-                         Reference Network Between Context Files (n = 514 reference pairs)
dian, IQR, and Cliff’s 𝛿for tool-adopting repositories, each                                                                                                     300
compared against the complement of non-adopting reposito-             CLAUDE.md      1         309         0          9          0          36
ries. Significant differences (BH-adjusted) are in bold.                                                                                                                250


                                                                                                               AGENTS.md      35          9          0          11          0          33
                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                (Source)                                                                                        200
   Agentic tool  Age (years)   Contrib.     Commits      Size (KB)
    All                         6.7         41            2,119           39k                                                                        Category  GEMINI.md      2          29          0          1          0          7             150
    (𝑛=2,853)            (4.3–9.4)    (19–104)      (965–5,073)    (9,280–132k)                                    File
   Claude                 6.2∗∗∗         40            2,216           41k
    (𝑛=1,297)           (4.1–9.2)    (19–110)      (986–5,260)    (9,915–152k)                         Instructions      1          9          0          0          0          9             100                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           Referencing
                      𝛿=-0.08     𝛿=0.01          𝛿=0.03         𝛿=0.04
    Copilot                7.1∗∗∗         42            2,231           45k                                                                                                          50
    (𝑛=957)            (5.0–9.7)    (19–113)     (1,001–5,607)    (9,958–143k)                         .cursorrules      0          8          0          2          0          3
                      𝛿=0.11     𝛿=0.03          𝛿=0.04         𝛿=0.04
   AGENTS.md                6.9         42         1,841∗∗         24k∗∗∗                             CLAUDE.md  AGENTS.mdReferencedGEMINI.mdFile CategoryInstructions(Target).cursorrules     Other
    (𝑛=493)              (4.2–9.5)     (18–88)     (869–3,980)    (7,753–81k)
                       𝛿=0.03     𝛿=-0.04        𝛿=-0.10        𝛿=-0.13
                                                              Figure 7: Reference-only Context Files. Examples of other
    Cursor                 5.5∗∗∗        52∗         2,780∗∗∗         75k∗∗∗
    (𝑛=327)            (3.4–7.9)   (23–118)   (1,264–6,029)    (21k–198k)          files include README.md and CONTRIBUTING.md.
                      𝛿=-0.20     𝛿=0.10         𝛿=0.14        𝛿=0.22

   Gemini                    6.7       62∗∗∗         3,301∗∗∗          57k∗
    (𝑛=175)              (4.5–9.4)   (30–139)   (1,274–9,688)    (15k–189k)
                       𝛿=0.01     𝛿=0.19         𝛿=0.19        𝛿=0.11
    Codex∗∗∗∗                  7.6         46            6,014         505k∗        6.2  Configuration Mechanism: Skills
    (𝑛=4)                (4.6–11)     (32–62)     (4,997–6,514)   (153k–939k)
                       𝛿=0.12     𝛿=-0.07          𝛿=0.48        𝛿=0.66         Skills were introduced by Anthropic and now serve as an open
Note: Mann–Whitney U test (two-sided) comparing each tool’s adopters against non-      standard for extending agentic AI tools with specialized contex-
adopters        (complement),                     with Benjamini–Hochberg                                            (BH) FDR                                                            correction                                                                              (6 categories                                                                           tual knowledge and workflows. Skills bundle prompts, tools, and
                              ∗𝑝<× 4 metrics         = 24 comparisons).                                 Effect sizes: Cliff’s delta.                                                                 0.05; ∗∗𝑝<                                                                              0.01; ∗∗∗
                                                             documentation that an agent can invoke on demand. Each Skill𝑝< 0.001 (adjusted). ∗∗∗∗Interpret Codex results with caution due to sample size.
                                                                                       is a directory containing a SKILL.md file with YAML frontmatter
                                                                      (name, description) and instructions in the body. The specifica-
                                                                         tion recommends that SKILL.md files contain fewer than 500 lines,
                                                              with detailed material moved to separate files [1]. To provide de-
                                                                             tailed information and instructions, Skills can include additional
                                                                   resource directories loaded by agents when required:
references (353) and, when acting as a pointer, most frequently
referenced CLAUDE.md; the same pairing pattern appears in the          (1) scripts/ contains executable code that agents can run. Lan-
creation-order analysis.                                             guage options include Python, Bash, and JavaScript.

## Page 8

AIware ’26, July 6–7, 2026, Montreal, QC, Canada                                                                                                             Galster et al.

  (2) references/ contains documentation that an agent can read     6.4  Threats to Validity
    when needed. This can include technical references, templates    We organize this section following established guidelines [23].
     or structured data and other domain-specific files.
  (3) assets/ contains static resources, such as templates (docu-         Construct validity: Our heuristics (Table 1) detect the presence of
    ment templates, configuration templates), images (diagrams,      configuration artifacts but not whether the corresponding tool is ac-
     examples) and data files (lookup tables, schemas).                   tively used, and a generic file such as AGENTS.md could in principle
                                                                            refer to any kind of AI agent, not only those used for software de-  We found 601 Skills in 158 repositories. On average, these repos-
itories use 3.8 Skills (𝑚𝑖𝑛= 1.0; 𝑚𝑎𝑥= 28.0; 𝑚𝑒𝑑𝑖𝑎𝑛= 2). The      velopment. Two sampling filters mitigate this threat: The language
                                                                                          filter restricts repositories to the ten most common programmingdistribution is right-skewed: most repositories define only one or
                                                                languages on GitHub (Python, TypeScript, JavaScript, Go, Java,two Skills, while a few define eight or more (see Figure 5). Only
                                                            C++, Rust, PHP, C#, and C) so that every repository in our sample29 of the 601 Skills (4.8%) exceeded the 500-line recommendation.
                                                                                           is most likely a software project, and the “engineered project” clas-Repositories defining Skills show the same language distribution
                                                                             sification further excludes, among others, tutorials and resource-as the overall agentic-tool sample, with TypeScript and Python
                                                                  aggregation repositories. We additionally scanned the completebeing the most common (see Figure 2).
                                                        commit history of every repository that had at least one configu-  We scanned all Skills directories for resource folders. Of the
                                                                        ration file for AI-authored commits, using author/committer iden-601 skills analyzed, the vast majority (514, 85.5%) included no addi-
                                                                                     tity fields (verified bot accounts such as copilot-swe-agent[bot]tional resources. Among those that did, the most common patterns
                                                            and claude[bot]), git trailers (e.g., Co-authored-by), and commitwere a references directory and a scripts directory (35 skills
                                                            message patterns. Among the 2,853 repositories with at least oneeach, 5.8%). Eleven Skills (1.8%) combined both scripts and ref-
                                                                      configuration artifact, 2,058 (72.1%) also contain AI-authored com-erences, while an assets directory appeared in only four Skills
                                                                  mits from these tools, a lower bound because commit detection(0.7%). The remaining combinations, i.e., references with assets,
                                                                        requires explicit attribution that not every tool or workflow leavesand all three directories together, each occurred only once (0.2%). In
                                                                   behind. This provides direct evidence that detected artifacts aresummary, Skills mostly use static resources (documentation that
                                                                      associated with active AI-coding tool usage. The detection scriptsthe agent reads when needed) rather than dynamic resources, such
                                                          and full results are included in the supplementary material [11].as executable scripts that extend agent behavior.
                                                                           Additionally, for GitHub Copilot, Cursor, and Gemini, detected
6.3  Configuration Mechanism: Subagents                files apply to both conversational and agentic modes, so we can-
                                                                not isolate agentic usage. This limitation does not affect agentic-
Subagents are specialized AI agents to which agentic AI coding      only mechanisms such as Skills and Subagents, nor the broader
tools or other agents can delegate tasks. They share the same YAML     AGENTS.md trend. Although multi-tool overlap could conflate tool-
frontmatter structure as Skills but operate within their own context       specific patterns, 85.4% of tool-adopting repositories configure a
window and return results to the parent agent, whereas Skills       single tool, limiting this concern. To verify that detected artifacts
execute within the calling agent’s context [4, 7].                     contain meaningful content, we programmatically scanned all con-
  We found 450 Subagents across 131 repositories. On average,      figuration files across the eight artifact types. We excluded empty
these repositories use 3.44 Subagents (𝑚𝑖𝑛= 1.0; 𝑚𝑎𝑥= 17.0;        files, files inside vendored directories (i.e., bundled copies of third-
𝑚𝑒𝑑𝑖𝑎𝑛= 2). As with Skills, the distribution is right-skewed: most      party dependencies, such as node_modules/ or vendor/), and files
repositories define only one or two Subagents, while a few de-     our earlier “.claude-plugin parent” rule had over-collected from
fine eight or more (Figure 5). Claude Code’s Subagents can have      nested submodules. This reduced the initial 2,926 detected reposito-
their own memory, i.e., a persistent directory that survives across       ries to 2,853 through two cleanup steps. The first step removed 45
interactions and can build up knowledge over time, e.g., to store       repositories whose detected configurations were all discarded: 42
debugging insights [4]. However, we did not find repositories that       repositories whose only artifacts came from vendored dependencies
store such memory files.                                     and 3 removed for other reasons such as empty files. The second
                                                                     step excluded a further 28 repositories whose only configuration
  RQ3 (Summary):                                                               files were in spec directories (e.g., .claude/, .cursor/) but did not
   • Context Files: The most common artifacts were CLAUDE.       match any of the eight named mechanisms or AGENTS.md.
                                                                                     Finally, one of the authors used Claude Code (Opus 4.6 with high      md, AGENTS.md and copilot-instructions.md. File cre-
                                                                                    effort) to check all 451 files with ten or fewer lines. Of these, 396 con-      ation and reference patterns revealed that CLAUDE.md and
                                                                      tained substantive configuration content (e.g., coding conventions,     AGENTS.md serve as de facto standards, with AGENTS.md
                                                                agent definitions, tool settings), 51 were reference-only files ana-     becoming a tool-agnostic standard adopted across tools.
   • Skills: Despite their extensibility, most repositories that         lyzed separately in Section 6, and four were borderline cases (e.g.,
                                                                 a bare heading or filename). The supplementary material includes     adopt Skills only define one or two and predominantly
                                                                   the inspection script, the checked files, and their classification.     use static documentation rather than dynamic scripts.
   • Subagents: Usage patterns match those of Skills, with
                                                                               Internal validity: We classified repositories as “engineered” soft-
     most repositories defining only one or two. No repos-
                                                         ware projects based on their README content. During iterative
       itories use the persistent memory feature available for
                                                            prompt development, we tested GPT-5-mini, GPT-5-nano, and GPT-
     Claude Code’s Subagents.
                                                                                        5.2. We selected GPT-5.2 because it produced fewer “unsure” labels

## Page 9

Harness Engineering for Agentic AI Coding Tools                                                                 AIware ’26, July 6–7, 2026, Montreal, QC, Canada


and spot-checks revealed that it produced fewer false positives and         files. Future work should assess whether deeper configuration leads
negatives. We used a single labeling run; 2,204 “unsure” cases (often       to measurable performance gains, extending early evidence on the
due to inaccessible linked resources) were excluded. Future work      impact of Context Files [16].
should assess the reliability of this approach by adding alternative
models and configurations. Detection heuristics were designed by          Distinct tool ecosystems: Configuration practices differ across
one author and cross-checked by two different authors. Tool con-       tools: Claude Code repositories use the broadest range of mech-
ventions evolve quickly; new mechanisms may not yet be captured.      anisms, Cursor projects emphasize Rules and Commands, and
                                                                   Copilot repositories rarely extend beyond Context Files. These
   External validity: Our study covers only open-source repositories       differences likely reflect the configuration options each tool exposes
on GitHub; practices in proprietary or enterprise settings may differ.      (see Table 1). Repository characteristics also differ: Cursor reposito-
We selected repositories showing established engineering practices,       ries tend to be younger and larger, while Gemini repositories show
but cannot claim representativeness for closed-source development,      higher activity levels (see Table 3). It remains an open question
nor did we examine variation across application domains. Finally,     whether these tool-specific configuration practices will converge
our findings are a point-in-time snapshot (February 2026) of a field      as tool capabilities increasingly overlap, or whether distinct usage
whose conventions are still consolidating.                            patterns will persist.

7  Discussion                                                           Practical implications and future directions: Table 1 helps devel-
                                                                 opers understand available configuration mechanisms. Based onOur study offers a first cross-tool snapshot of configuration mech-
                                                                our findings, we highlight four implications for practitioners. First,anisms and their artifacts across five agentic AI coding tools and
                                                    Context Files, particularly AGENTS.md, are the simplest entry2,853 GitHub repositories. Below, we discuss the implications of our
                                                                     point for configuring agentic tools and are already widely adopted.findings. These mechanisms are a repository-level record of harness
                                                                  Second, developers who rely on multiple tools should maintain anengineering. Developers widely adopt the static context mecha-
                                                           AGENTS.md file as the shared core configuration, given its cross-toolnisms (e.g., Context Files) but rarely the executable and external
                                                                support and the reference patterns we observed. When multipleones (e.g., Skills with scripts, Hooks, and MCP). Harness engineer-
                                                      Context Files coexist, teams may benefit from structuring them hi-ing in open source today is therefore mostly context engineering.
                                                                           erarchically (e.g., using tool-specific files as adapters that reference
   Standardization around AGENTS.md: Our results show conver-     a shared core file). Third, for recurring, well-defined workflows,
gence on AGENTS.md as a tool-agnostic configuration file. Creation      Skills offer the option of bundling scripts and structured resources,
order analysis shows that CLAUDE.md typically appears first with      but in practice most Skills do not include such resources. Finally,
AGENTS.md added later (Figure 6). Reference patterns confirm this:      adopting tool-specific mechanisms such as Rules or Commands
CLAUDE.md most frequently points to AGENTS.md (301 cases), which       ties workflows to a specific tool.
receives 353 incoming references overall, far more than any other        For researchers, our findings motivate longitudinal studies to
file type. Together, these patterns suggest bottom-up convergence      track how configuration practices evolve as tools mature, and con-
on AGENTS.md across tools, driven by developer practice rather       trolled studies to assess whether Skills with executable resources
than vendor mandate. This is further reinforced by the 493 reposi-      or dedicated Subagents provide measurable benefits over Context
tories that use AGENTS.md without any tool-specific configuration,      Files alone [16]. Given that some repositories configure multiple
indicating that developers adopt it as a tool-agnostic standard. At       tools (Section 5.1), research should also investigate how conflicts
the same time, layering multiple context files in a single reposi-     between overlapping instructions across files can be detected and
tory creates a risk of redundant or conflicting instructions. Native      resolved. Our data collection and analysis pipeline [11] supports
AGENTS.md support is already provided by Copilot, Cursor, and      such ongoing analyses.
Codex; Claude Code, despite being the most popular tool, does not          Finally, our findings represent a point-in-time snapshot. The
yet support it (Section 6), creating a clear gap between developer      trends we identify—toward standardization around AGENTS.md, lim-
practice and tool capability.                                             ited adoption of advanced mechanisms, and tool-specific configu-
                                                                       ration practices—are early empirical signals rather than settled
   Limited adoption of advanced mechanisms: Adoption of all three
                                                                          findings.
mechanisms remains limited. For each mechanism, most reposito-
ries include only one or two artifacts (Figure 5). Moreover, 85.5%
                                               8  Conclusions
of Skills do not include additional resources, and when resources
are present, static documentation (references/) is as common as     Our study provides the first systematic, repository-level analysis of
executable scripts (scripts/). Skills therefore function primarily      harness engineering for agentic AI coding tools, identifying eight
as structured text rather than executable scripts. We also found      configuration mechanisms across five tools and analyzing their
no evidence of repositories using the persistent memory feature      adoption in 2,853 GitHub repositories. Three findings stand out.
of Claude Code’s Subagents.                                                 First, Context Files dominate and are often the only mechanism
   This gap likely reflects both the novelty of these mechanisms       present. AGENTS.md is adopted across tools as a tool-agnostic stan-
and the effort required to configure them. Developers may pre-      dard, even when a developer’s primary tool does not yet support
fer the simplest mechanism (i.e., Context Files), since defining         it natively. Second, few repositories adopt advanced mechanisms
executable Skills with scripts and structured resources requires      such as Skills and Subagents; most Skills do not bundle scripts
more design and maintenance effort than authoring Markdown      or other executable resources, and we found no repositories using

## Page 10

AIware ’26, July 6–7, 2026, Montreal, QC, Canada                                                                                                             Galster et al.


the persistent memory feature available for Claude Code’s Sub-            2601.20404 To appear at the 1st Journal Ahead Workshop (JAWs@ICSE 2026).
agents. Third, distinct configuration practices are forming around        [17] Damon McMillan. 2026. Structured Context Engineering for File-Native Agentic
                                                                                        Systems: Evaluating Schema Accuracy, Format Effectiveness, and Multi-File
different tools: Claude Code repositories use the broadest range            Navigation at Scale. arXiv:2602.05447 [cs.SE] doi:10.48550/arXiv.2602.05447
of mechanisms, Cursor projects emphasize Rules and Commands,        [18] Lingrui Mei, Jiayu Yao, Yuyao Ge, Yiwei Wang, Baolong Bi, Yujun Cai, Jiazhi Liu,
                                                                           Mingyu Li, Zhong-Zhi Li, Duzhen Zhang, Chenlin Zhou, Jiayi Mao, Tianze Xia,
and Copilot repositories rarely extend beyond Context Files.                 Jiafeng Guo, and Shenghua Liu. 2025. A Survey of Context Engineering for Large
   For practitioners, AGENTS.md is a natural starting point for con-           Language Models. arXiv:2507.13334 [cs.CL] doi:10.48550/arXiv.2507.13334
figuring agentic tools, especially in multi-tool environments, and        [19] Seyedmoein Mohsenimofidi, Matthias Galster, Christoph Treude, and Sebastian
                                                                                                       Baltes. 2025.  Context Engineering for AI Agents in Open-Source Software.
Skills offer further options for encoding recurring workflows             arXiv:2510.21413 [cs.SE] doi:10.48550/arXiv.2510.21413 To appear at the 23rd
through scripts and structured resources. Tool providers should          IEEE/ACM International Conference on Mining Software Repositories (MSR
                                                                                                     2026), Rio de Janeiro, Brazil.
improve onboarding for Skills and Subagents, which few reposi-        [20] Nuthan Munaiah, Steven Kroh, Craig Cabrey, and Meiyappan Nagappan. 2017.
tories use despite their support for executable scripts and isolated             Curating GitHub for engineered software projects. Empir. Softw. Eng. 22, 6 (2017),
agent contexts. For researchers, controlled studies should determine             3219–3253. doi:10.1007/S10664-017-9512-6
                                                                                            [21] OpenAI. 2025. Introducing Codex. https://openai.com/index/introducing-codex/.
whether richer configuration improves outcomes over Context        [22] Romain Robbes, Théo Matricon, Thomas Degueule, André C. Hora, and Ste-
Files alone, and longitudinal research should track how these pat-            fano Zacchiroli. 2026. Agentic Much? Adoption of Coding Agents on GitHub.
terns evolve as tools mature and developer norms consolidate.                arXiv:2601.18341 [cs.SE] doi:10.48550/arXiv.2601.18341
                                                                                            [23] Per Runeson and Martin Höst. 2009. Guidelines for conducting and reporting
                                                                                           case study research in software engineering. Empir. Softw. Eng. 14, 2 (2009),
References                                                                         131–164. doi:10.1007/S10664-008-9102-8
                                                                                            [24] Pranab Sahoo, Ayush Kumar Singh, Sriparna Saha, Vinija Jain, Samrat Mondal, [1]  agentskills.io. 2026. Agent Skills. https://agentskills.io/.
                                                                                and Aman Chadha. 2024. A Systematic Survey of Prompt Engineering in Large [2] agentsmd community. 2025. AGENTS.md: A Simple, Open Format for Guiding
                                                                                  Language Models: Techniques and Applications. arXiv:2402.07927 [cs.AI] doi:10.     Coding Agents. Website. https://agents.md/ Accessed 2026-01-18.
                                                                                             48550/arXiv.2402.07927 [3] Anthropic. 2025. Claude 3.7 Sonnet and Claude Code. https://www.anthropic.
                                                                                            [25] Helio Victor F. Santos, Vitor Costa, João Eduardo Montandon, and Marco Túlio     com/news/claude-3-7-sonnet.
                                                                                                 Valente. 2025. Decoding the Configuration of AI Coding Agents: Insights from [4] Anthropic. 2026. Create custom subagents. https://code.claude.com/docs/en/sub-
                                                                                    Claude Code Projects. arXiv:2511.09268 [cs.SE] doi:10.48550/arXiv.2511.09268      agents.
                                                                                            [26] Philipp Schmid. 2025. The New Skill in AI is Not Prompting, It’s Context Engi- [5] anthropics/claude-code on GitHub. 2026. Feature Request: Support AGENTS.md.
                                                                                                neering. https://www.philschmid.de/context-engineering.     https://github.com/anthropics/claude-code/issues/6235.
                                                                                            [27] SEART. 2025. GitHub Search. https://seart-ghs.si.usi.ch/. [6] Worawalan Chatlatanagulchai, Hao Li, Yutaro Kashiwa, Brittany Reid, Kundjana-
                                                                                            [28] Agnia Sergeyuk, Yaroslav Golubev, Timofey Bryksin, and Iftekhar Ahmed. 2025.      sith Thonglek, Pattara Leelaprute, Arnon Rungsawang, Bundit Manaskasemsak,
                                                                                   Using AI-based coding assistants in practice: State of affairs, perceptions, and    Bram Adams, Ahmed E. Hassan, and Hajimu Iida. 2025. Agent READMEs: An
                                                                           ways forward. Information and Software Technology 178 (2025), 107610. doi:10.     Empirical Study of Context Files for Agentic Coding. arXiv:2511.12884 [cs.SE]
                                                                                                   1016/j.infsof.2024.107610     doi:10.48550/arXiv.2511.12884
                                                                                            [29] Stack Exchange Inc. 2026. Stack Overflow Developer Survey 2025: AI Agent out- [7] Cursor. 2026. Subagents. https://cursor.com/docs/context/subagents.
                                                                                                of-the-box tools. https://survey.stackoverflow.co/2025/ai/#3-ai-agent-out-of-the- [8] Ozren Dabic, Emad Aghajani, and Gabriele Bavota. 2021. Sampling Projects in
                                                                                                  box-tools.    GitHub for MSR Studies. In 18th IEEE/ACM International Conference on Mining
                                                                                            [30] Valerio Terragni, Annie Vella, Partha Roop, and Kelly Blincoe. 2025. The Future of     Software Repositories, MSR 2021, Madrid, Spain, May 17-19, 2021. IEEE, Madrid,
                                                                                        AI-Driven Software Engineering. ACM Trans. Softw. Eng. Methodol. 34, 5, Article     Spain, 560–564. doi:10.1109/MSR52588.2021.00074
                                                                                      120 (May 2025), 20 pages. doi:10.1145/3715003 [9] DAIR.AI Prompt Engineering Guide. 2025.  Elements of a Prompt  | Prompt
                                                                                            [31] Hugo Villamizar, Jannik Fischbach, Alexander Korn, Andreas Vogelsang, and     Engineering Guide. https://www.promptingguide.ai/introduction/elements.
                                                                                        Daniel Méndez. 2025. Prompts as Software Engineering Artifacts: A Research[10] Matthias Galster, Seyedmoein Mohsenimofidi, Jai Lal Lulla, Muhammad Auwal
                                                                            Agenda and Preliminary Findings. In Product-Focused Software Process Improve-     Abubakar, Christoph Treude, and Sebastian Baltes. 2026. Configuring Agentic AI
                                                                               ment - 26th International Conference, PROFES 2025, Salerno, Italy, December 1-3,     Coding Tools: An Exploratory Study. In Proceedings of the 3rd ACM International
                                                                                                    2025, Proceedings (Lecture Notes in Computer Science). Springer, Cham, 470–478.     Conference on AI-Powered Software (AIware ’26). ACM, Montreal, QC, Canada.
                                                                                            doi:10.1007/978-3-032-12089-2_32     doi:10.1145/3805760.3814887
                                                                                            [32] John Yang, Carlos E. Jimenez, Alexander Wettig, Kilian Lieret, Shunyu Yao,[11] Matthias Galster, Seyedmoein Mohsenimofidi, Jai Lal Lulla, Muhammad Auwal
                                                                                          Karthik Narasimhan, and Ofir Press. 2024. SWE-agent: Agent-Computer Inter-     Abubakar, Christoph Treude, and Sebastian Baltes. 2026. Configuring Agentic AI
                                                                                                     faces Enable Automated Software Engineering. In Advances in Neural Information     Coding Tools: An Exploratory Study (Supplementary Material). doi:10.5281/zenodo.
                                                                                                 Processing Systems 38: Annual Conference on Neural Information Processing Sys-     18625980
                                                                                     tems 2024, NeurIPS 2024, Vancouver, BC, Canada, December 10-15, 2024. Curran[12] Hao He, Courtney Miller, Shyam Agarwal, Christian Kästner, and Bogdan
                                                                                                  Associates, Inc., Red Hook, NY, USA, 50528–50652. doi:10.52202/079017-1601     Vasilescu. 2025.  Speed at the Cost of Quality: How Cursor AI Increases
                                                                                            [33] Haoran Ye, Xuning He, Vincent Arak, Haonan Dong, and Guojie Song. 2026.     Short-Term Velocity and Long-Term Complexity in Open-Source Projects.
                                                                               Meta Context Engineering via Agentic Skill Evolution. arXiv:2601.21557 [cs.AI]     arXiv:2511.04427 [cs.SE] doi:10.48550/arXiv.2511.04427 To appear at the 23rd
                                                                                                doi:10.48550/arXiv.2601.21557    IEEE/ACM International Conference on Mining Software Repositories (MSR
                                                                                            [34] Qizheng Zhang, Changran Hu, Shubhangi Upasani, Boyuan Ma, Fenglu Hong,      2026), Rio de Janeiro, Brazil.
                                                                                    Vamsidhar Kamanuru, Jay Rainton, Chen Wu, Mengmeng Ji, Hanchen Li, Urmish[13] Dexter  Horthy.  2025.     Getting AI  to Work  in Complex  Codebases.
                                                                                        Thakker, James Zou, and Kunle Olukotun. 2025. Agentic Context Engineering:     https://github.com/humanlayer/advanced-context-engineering-for-coding-
                                                                                          Evolving Contexts for Self-Improving Language Models. arXiv:2510.04618 [cs.CL]     agents/blob/main/ace-fca.md.
                                                                                                doi:10.48550/arXiv.2510.04618[14] Shaokang Jiang and Daye Nam. 2025. Beyond the Prompt: An Empirical Study of
                                                                                            [35] Yifan Zhang, Yang Yuan, Mengdi Wang, and Andrew Chi-Chih Yao. 2025. Monadic     Cursor Rules. arXiv:2512.18925 [cs.SE] doi:10.48550/arXiv.2512.18925 To appear
                                                                                      Context Engineering. arXiv:2512.22431 [cs.AI] doi:10.48550/arXiv.2512.22431      at the 23rd IEEE/ACM International Conference on Mining Software Repositories
                                                                                            [36] Chenyu Zhou, Huacan Chai, Wenteng Chen, Zihan Guo, Rong Shan, Yuanyi Song,    (MSR 2026), Rio de Janeiro, Brazil.
                                                                                             Tianyi Xu, Yingxuan Yang, Aofan Yu, Weiming Zhang, Congming Zheng, Jiachen[15] Eirini Kalliamvakou, Georgios Gousios, Kelly Blincoe, Leif Singer, Daniel M.
                                                                                       Zhu, Zeyu Zheng, Zhuosheng Zhang, Xingyu Lou, Changwang Zhang, Zhihui Fu,    Germán, and Daniela E. Damian. 2014. The promises and perils of mining
                                                                                       Jun Wang, Weiwen Liu, Jianghao Lin, and Weinan Zhang. 2026. Externalization     GitHub. In 11th Working Conference on Mining Software Repositories, MSR 2014.
                                                                                                 in LLM Agents: A Unified Review of Memory, Skills, Protocols and Harness    ACM, Hyderabad, India, 92–101. doi:10.1145/2597073.2597074
                                                                                            Engineering. arXiv:2604.08224 [cs.SE] doi:10.48550/arXiv.2604.08224[16]  Jai Lal Lulla, Seyedmoein Mohsenimofidi, Matthias Galster, Jie M. Zhang, Sebas-
      tian Baltes, and Christoph Treude. 2026. On the Impact of AGENTS.md Files on
     the Efficiency of AI Coding Agents. arXiv:2601.20404 [cs.SE] doi:10.48550/arXiv.      Received 2026-02-15; accepted 2026-03-28
