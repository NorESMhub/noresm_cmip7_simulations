# Workflow

This directory contains the code that generates the
[NorESM3 CMIP7 Simulation Tracker Dashboard](https://ns9560k.web.sigma2.no/datalake/diagnostics/noresm/cmip7_planning/index.html).
This document describes what the code does. The steps that people running
simulations need to follow are described on the web page itself, in the
[Workflow](https://ns9560k.web.sigma2.no/datalake/diagnostics/noresm/cmip7_planning/index.html#workflow)
section.

The tracker consists of the following two files on NIRD.

```
/nird/datalake/NS9560K/www/diagnostics/noresm/cmip7_planning/index.html
/nird/datalake/NS9560K/www/diagnostics/noresm/cmip7_planning/progress.json
```

`index.html` is the generated web page and contains the list of runs, along
with each run's experiment, resolution, number of members and number of years
in the simulation. `progress.json` contains the progress of each run and is
read by the web page each time the page is opened in a browser.

## Inputs and requirements

### Input files

The inputs fall into three groups: what the page is built from, what is read
from GitHub, and what is read from NIRD.

#### The page

- **The experiments spreadsheet**

  The DECK_FASTTRACK tab of the
  [NorESM3 CMIP7 experiments spreadsheet](https://docs.google.com/spreadsheets/d/1PZQHmOHVENJeCqwSfk4wfp8okQXw60Bv/edit?gid=13331701#gid=13331701)
  contains each experiment's tier, activity, compset, required model
  components, number of members and number of years. `nird_progress.py`
  downloads the tab as CSV each time it runs, so a change to the spreadsheet
  reaches the web page at the next run, without being reviewed. The spreadsheet
  must stay readable by anyone with the link, since NIRD reads it without
  signing in.

- **`scheduler_template.html`**

  This file contains the web page's layout, text and JavaScript.

#### GitHub

- **The case issues**

  The case issues are the issues in
  [NorESMhub/noresm_cmip7_simulations](https://github.com/NorESMhub/noresm_cmip7_simulations/issues).
  Each issue corresponds to one case.

- **The run scripts**

  The run scripts are in the
  [scripts](https://github.com/NorESMhub/noresm_cmip7_simulations/tree/CMIP7_Runscripts/scripts)
  directory on this repository's `CMIP7_Runscripts` branch. There is one run
  script for each case, and the name of each run script starts with the number
  of its case issue. Each run script is in `scripts/<MIP>/<experiment>/`, such
  as `scripts/CMIP/piControl/`, and this directory gives the case's experiment.

- **The CMORization issues**

  The CMORization issues are the issues in
  [NorESMhub/CMIP7_CMOR-Publish](https://github.com/NorESMhub/CMIP7_CMOR-Publish/issues).

#### NIRD

- **The model output**

  The model output of each case is archived on NIRD in
  `/nird/datalake/NS9560K/noresm3/cases/<case>`. This directory contains the
  case's history files, restart files and timing files.

- **The cmip7-prep output**

  cmip7-prep writes the CMORized atmosphere, land, sea ice and land ice output
  of each case to a directory named after the case,
  `/nird/datapeak/NS9560K/noresm3/cmip7prep/<case>`.

- **The cmor4cmip7 output**

  cmor4cmip7 writes the CMORized ocean and ocean biogeochemistry output of each
  simulation to
  `/nird/datapeak/NS9034K/.CMIP7/NorESM3-<resolution>/<experiment>/<variant>`.
  The experiment is the directory of the case's run script, such as
  `piControl`, and the variant is the case issue's label, such as `r1i1p1f1`.
  When a simulation is continued in a new case, cmor4cmip7 writes the output of
  all of the simulation's cases to this one directory.

### Requirements

- The scripts need Python 3.8 or later, the Python standard library and yaml,
  which `nird_progress.py` reads its settings with. `global_means.py` also
  needs netCDF4 and numpy to read the global means. Without them
  `nird_progress.py` keeps the global means from the last run and says so. On NIRD, `source
  workflow/setup_nird.sh` loads the modules and activates a Python environment
  with all three.
- The scripts are run on NIRD, in the repository's clone at
  `/projects/NS9560K/www/diagnostics/noresm/noresm_cmip7_simulations`.
- The user running the scripts needs read access to
  `/nird/datalake/NS9560K/noresm3/cases`,
  `/nird/datapeak/NS9560K/noresm3/cmip7prep` and
  `/nird/datapeak/NS9034K/.CMIP7`,
  along with write access to
  `/nird/datalake/NS9560K/www/diagnostics/noresm/cmip7_planning`.
- The scripts need internet access to `api.github.com`,
  `raw.githubusercontent.com` and `docs.google.com`. GitHub and the spreadsheet
  are read anonymously, without a token.

## Scripts

| File | What it does | When it is run |
|---|---|---|
| `nird_progress.py` | It reads the GitHub issues and the run scripts, downloads the spreadsheet and builds `index.html` from it with `build_scheduler.py`. It then reads the case directories on NIRD and the CMORization directories, and writes `progress.json`. A case's directory on NIRD that can't be read is left out of that case with a warning, and the script carries on. If GitHub, the spreadsheet or `global_means.yaml` can't be read, or the page can't be built, it updates neither file. | It is run on NIRD whenever the tracker is to be updated: after new output reaches NIRD, or after the spreadsheet changes. The current plan is to run this as a daily cron job on NIRD. |
| `build_scheduler.py` | It holds the cost table, and the code that builds `index.html` from the spreadsheet and `scheduler_template.html`. | It is not run on its own: `nird_progress.py` uses it to build the page. |
| `scheduler_template.html` | It holds the web page's layout, text and JavaScript, and becomes `index.html`. Its JavaScript reads `progress.json` and fills in the tracker. | Its JavaScript runs in the browser each time the web page is opened. |
| `setup_nird.sh` | It loads the modules on NIRD and activates the Python environment that `nird_progress.py` needs. It must be sourced, `source workflow/setup_nird.sh`, so the environment stays in the shell. | Before running `nird_progress.py` on NIRD, in the same shell. |
| `global_means.py` | It reads `global_means.yaml` and computes a case's global annual values from its history files, with one reader for each realm: `atm` for CAM, `lnd` for CLM, `ocn` for BLOM and `glc` for CISM. It doesn't depend on the rest of the tracker, so it can be used on its own, for example from a notebook. | `nird_progress.py` imports it. A new realm is a reader added to its `REALMS` and a list added to `global_means.yaml`. |
| `nird_tracker.cron` | It holds the cron jobs that run `nird_progress.py` on NIRD: every day at 08:30, 14:30 and 20:30, and on Monday, Wednesday and Friday at 03:00 with `--remeasure-storage`. They write their output to `logs/` in the clone. | It is installed with `crontab`, on the login node the jobs run on, and again after each change to it. |
| `nird_progress.yaml` | It holds the settings `nird_progress.py` runs with: the GitHub repositories and the run scripts' branch, the spreadsheet and its tab, the paths on NIRD it reads and writes, the kinds of file it publishes from the validation reports, and how long a cmip7-prep log may go unchanged before the run may have stopped. How files and names are read stays in the script. | `nird_progress.py` reads it on every run, and stops with a message if a setting is missing, unknown or of the wrong type. |
| `global_means.yaml` | It lists the variables whose global annual values the page plots, in four lists: `atm`, from the CAM history files, where a name can be a sum or difference such as `FSNT-FLNT`, or one month of each year such as `ICEFRAC@Mar`, `lnd`, from the CLM history files, `ocn`, from the BLOM history files, and `glc`, from Greenland's CISM history files. Each has a name, a label and its units. | `nird_progress.py` reads it on every run. A variable added to it is read for every year of every case on the next run. |

### `build_scheduler.py`

`build_scheduler.py` is not run on its own. It holds the cost table, which is
changed by editing it there, and the code `nird_progress.py` uses to build
`index.html` in five steps.

1. It reads the experiments from the spreadsheet's tab, which
   `nird_progress.py` has downloaded. Rows above the header row, the one with
   an `experiment_id` column, are notes and are skipped.
2. It chooses which experiments are run at each resolution from the
   spreadsheet's Resolution column, column L. An experiment marked `LM` is run
   at LM, one marked `LM, MM` at both, and one with nothing there is not run.
   Each experiment at each of its resolutions is a run, e.g. `historical LM`.
   The plan is changed in the spreadsheet, and reaches the page at the next run
   of `nird_progress.py`. The column is found by its heading, `Resolution`, so
   columns may be added or moved before it.
3. It gives each run an estimated cost and throughput. The estimates come from
   the `COSTS` table in `build_scheduler.py`, which has one estimate for each
   model configuration, e.g. `NorESM3 LM` for the coupled model at LM
   resolution. An estimate can name the experiments it applies to, e.g.
   `abrupt-4xCO2` for `NorESM3 4xCO2 LM`. Any other run is given an estimate by
   its required model components and its experiment's name: land-only for
   LAND, DCPP for a DCPP activity, AMIP for AGCM or nAGCM (a nudged
   atmosphere), ESM for an experiment whose name starts with `esm-`, and
   otherwise the coupled model, at its resolution. The spreadsheet's compsets
   are not read. A configuration whose cost and throughput aren't known yet,
   such as land-only or DCPP, is listed in `COSTS` without them. Its runs are
   tracked as usual and marked in CPU cost as not yet costed, until timing
   files supply the numbers. A run whose configuration is not in `COSTS` at all
   is left out of the web page, and `nird_progress.py` prints a warning about it.
4. It takes the number of members and years of each run from the spreadsheet.
   It also reads the `Type of output` column, for the output a run is planned to
   write besides the base output: "high frequency" or "hf" means `hf`, and
   "aerocom" or "aerosol" means `aerosol`. Storage cost uses it for the storage
   of a run that has no run script yet.
5. It writes the runs and their estimates into a copy of
   `scheduler_template.html`, which `nird_progress.py` then writes as
   `index.html`.

### `nird_progress.py`

`nird_progress.py` generates `progress.json`, and then the web page,
`index.html`, in the same directory. On NIRD it is always run with no
arguments, as follows. The paths on NIRD that it reads and writes are set in
`nird_progress.yaml`, next to it. Before it runs, `workflow/setup_nird.sh` is sourced, in the
same shell, to load the modules and activate the Python environment with
netCDF4, numpy and yaml.

```bash
source workflow/setup_nird.sh
python3 -I workflow/nird_progress.py
```

The web page shows how far each case has run, how much of its output has been
CMORized, what it costs and how much storage it needs. The script collects this
information for every case issue, as described in the sections below.

The script writes `index.html` as soon as it has read GitHub and built the
page, before it reads the case directories on NIRD. So a change to the template
shows at once, and the global means fill in on the page as each case is read.
It writes `progress.json` once it has read everything. The script stops with a
message saying why, and both files stay as they were, if any of the following
happens:

- GitHub can't be read.
- GitHub's reply is not a list of issues, each with a number, a title, labels
  and a user, such as when GitHub sends an error message instead.
- No case issues are read at all.
- No run scripts are found, a run script can't be read, an issue has more than
  one run script, or a run script is not in an experiment directory,
  `scripts/<MIP>/<experiment>/`.
- The spreadsheet can't be downloaded, or has no runs in the plan.
- The page can't be built or written.

It writes each file to a temporary file and then moves it into place, so that
the web page never reads a half-written file. The validation reports are
copied just before `progress.json` is written, so if it can't be written, the
page, `global_means.json` and the copies may already be new; the script's
message then says so. `global_means.json` is saved as each case is read, so
that a run that stops keeps what it has read. Each run's temporary files have names of their own, so a
file left by a run that was stopped can't get in the way. Everything the
script writes in the page's directory, including the copies of the validation
reports, gets that directory's group and is writable by the group, whatever
the umask of whoever runs it. So anyone in the group can run the script after
someone else has. For each
issue, the script also prints one line with the issue's labels, the case's
latest model date and its start date. A case with no output yet is marked
"no output on NIRD".

#### Arguments

The script's two arguments are needed only for testing a change without
touching the published page, or for measuring the output again. They can be
combined.

| Argument | What it does |
| --- | --- |
| `out` | Writes `progress.json` here instead of to the published page's directory. `index.html` is written next to it. Use it to try a change to the template, the plan or the script. |
| `--remeasure-storage` | Measures every case's storage on NIRD again. Without it, a case's storage is taken from the last `progress.json` once it covers enough years. Use it after output on NIRD has been deleted or moved. The cost and throughput are not affected: they are read from the timing files on every run. |

The script always reads the issues and the run scripts from GitHub and
downloads the spreadsheet, so a run script must be pushed, and a change to the
spreadsheet made, before the tracker can use it. For example, the following
command writes a test copy of the page to `$HOME/tracker_test`, which must
exist.

```bash
python3 -I workflow/nird_progress.py $HOME/tracker_test/progress.json
```

#### Reading GitHub

The script reads every issue in `NorESMhub/noresm_cmip7_simulations` and in
`NorESMhub/CMIP7_CMOR-Publish`. It also reads each case's run script from the
[`CMIP7_Runscripts`](https://github.com/NorESMhub/noresm_cmip7_simulations/tree/CMIP7_Runscripts/scripts)
branch of `NorESMhub/noresm_cmip7_simulations`, below `scripts/`.

GitHub allows 60 anonymous requests an hour from one address, and every user on
NIRD shares that address. The script needs one request for each hundred issues
in each repository, and one for the list of run scripts: three while each
repository has fewer than a hundred issues. The run scripts
themselves come from GitHub's raw file server, which is not counted. If the limit
has been used up, by this script or by others on NIRD, the script stops, says
when it can be run again, and leaves `progress.json` and the page as they were.

#### The case and its owner

The script takes each case's name from its run script, not from the issue's
title: it is the last part of the path the script gives `create_newcase
--case`, with the script's shell variables filled in. The script is read, not
run. A variable's value is the last `name=value` line that sets it, and an
operation in the braces is applied as bash applies it: with
`noresm_ver="noresm3_0_beta32"`, `${noresm_ver##*_}` is `beta32`. In an `if`
block, only the branch whose test holds is read, when the test compares two
words with `==`, `=` or `!=`. With `resolution="ne16pg3_tn14_ais8gris4"`, the
test `[[ "${resolution%%_*}" == "ne16pg3" ]]` holds, so its branch's
`res_str="LM"` is read. Every branch of a test of any other kind is read. The script looks for the
case's output on NIRD in the directory of that name,
`/nird/datalake/NS9560K/noresm3/cases/<case>`. A part of the name the script only knows when it runs, such
as the date from `$(date +%Y%m%d)`, is taken from the one directory on NIRD
whose name fits. An unknown part stands for one part of the name without a
dot: the run script of piControl's #2, with `n1850GHGGaxg.LM.nor30b27.002.$(date +"%Y%m%d")`,
fits `n1850GHGGaxg.LM.nor30b27.002.20261016`, but not
`n1850GHGGaxg.LM.nor30b27.002.20261022.oxidtest`, a test made with the same
script, nor cmip7-prep's older output, `n1850GHGGaxg.LM.nor30b27.002.20261016.cmor`. If
several directories fit, the latest is used and the script says so. Until the
case has a directory on NIRD, the unknown part is `*` in `progress.json` and
in the script's output, and the Cases by experiment view leaves it out of the name.

A directory also fits when it spells the resolution or the version
differently, as long as the tracker reads them the same: #36's run script
names `NScen7mEsmGhgGaxg.ne16pg3_tn14_ais8gris4.noresm3_0_beta32.r1i1p1f1.036.$(date)`,
and its output is in `NScen7mEsmGhgGaxg.LM.beta32.r1i1p1f1.036.20261202`.
The directory's name is then the case's name on the page.

The issue's title is therefore only a label, and changing it changes nothing.
An issue whose run script names no case falls back to its title as the case
name. When the title and the case name differ, the script's line for the issue
gives the case name. An issue with no run script on the `CMIP7_Runscripts`
branch yet is left out, since its experiment is not known, and the script
prints a line saying so.

Issues with the `test` label are not CMIP7 runs and are left out. An issue's
title may have only letters, digits, `.`, `-` and `_`. Any other title, such as
one with a space for a run that is not set up yet, is a note, and the issue is
left out as soon as the issues are read, before anything from it is used. An issue whose case name is not of the form
`compset.LM.nor30b28...` or `compset.LM.beta28...` is also left out. The
grid's name, `ne16pg3_tn14_ais8gris4`, is read as `LM`, and
`noresm3_0_beta32` as `nor30b32`, for the cases already named that way, such
as #36. The case
name is the one the issue's run script gives `create_newcase --case`, not the
issue's title. A new case's name starts with its
compset's name exactly as the spreadsheet gives it, with a capital N, such as
`NHistGhgGaxg.LM.nor30b29a.r2i1p1f1.020.20261113`. The cases made before the
compset names were settled, such as #2, start with a small n; the script reads
both. For each issue left out, the script
prints a line saying why.

#### The case's experiment and labels

A case's experiment is the directory its run script is in,
`scripts/<MIP>/<experiment>/`: the script of #11,
`scripts/CMIP/piControl/011.piControl.LM.beta28.r1i1p1f1.20261102.sh`, makes
it a piControl case. A run script anywhere else stops the script, and nothing
is updated. The issue's labels give only:

- the variant, such as `r2i1p1f1`;
- `completed`, once the run has finished;
- `esgf`, once its data is on ESGF;
- `test`, for a case that is not a CMIP7 run, which is left out.

The web page shows a case once its experiment is a run in the plan at its
resolution and its issue has a variant label. Until then, the issue is listed
under "Not shown" below the tracker, together with the issues with no run
script yet and those whose case names are not of the form above. The line
groups the issues by a short reason, such as "no run script yet" or "case name
not in the agreed form", and hovering over an issue's number gives the whole
reason.

The case's owner is the person assigned to the issue. If several people are
assigned, all of them are owners, and the tracker shows them all, separated by
commas. If nobody is assigned, the owner is the person who opened the issue. A
run's owners are those of all its cases, each named once.

#### How far the case has run

The web page counts the years a case has simulated from the latest date in the
names of its history files, e.g. `<case>.cam.i.1930-01-01-00000.nc` in the
case's `atm/hist` directory. A year between the first and the last of these
files that has no file of its own is recorded as missing, and the web page shows
a red `gap` chip after the case's issue.

#### How the case started

The web page shows whether a case is a new start, continues an earlier case, or
branches from another experiment. The script finds this out from the case's run
script, whose name starts with the issue number. It reads `RUN_TYPE`,
`RUN_REFCASE`, `RUN_REFDATE` and `RUN_STARTDATE` from the script's calls to
`xmlchange`, as `KEY=value[,KEY=value]` or as `--id KEY --val value`. A call
is any command named `xmlchange`, whatever its path, anywhere on a line that is
not a comment: `./xmlchange`, `$CASEROOT/xmlchange`, or one after other
commands, as in `cd $CASEROOT && ./xmlchange`. A value that the script only
knows when it runs, such as one from `$(date)`, is left out. If `RUN_REFCASE`
is the name of another case, that case's issue is recorded as the parent.

#### The case's extra output

The script also reads which output the case writes besides the base output,
from the CMIP7 user_mods directory that the run script gives `create_newcase
--user-mods-dir`. The directory's name is `cmip7_history`, then `hf`, `aerocom`
or `base`, then `Ghg`, `ESM` or both. `hf` is recorded as `hf`, for
high-frequency output, and `aerocom` as `aerosol`, for the AeroCom aerosol
output: `cmip7_historyhfaerocomGhgESM` gives `["hf", "aerosol"]`, and a `base`
directory gives `[]`. The script's shell variables are filled in first, so
#37's `./create_newcase ${cn_args}` is read with the `--user-mods-dir` that
`cn_args` holds. A script that names no such directory records nothing.
The set comes from the directory's name only, not from what the directory sets.

#### The CMORization issues

The web page links each case to the CMORization issues that name it. The name
must appear on its own, so an issue that names a longer case name starting with
it, such as a test case's, is not linked. The script records the number and state of each of these issues, along with the
cmor tag version given in it.

#### cmip7-prep output

The web page shows how many years of each case cmip7-prep has CMORized.
When cmip7-prep starts a set of years, it makes `logs/<first>-<last>/` in the
case's directory in `cmip7prep/` and writes a log there for each step it runs,
finished or not. As the steps finish, it lists them in
`completed_steps_<first>-<last>.json`. The script records each set that has
either, so a set shows on the page as soon as it has started. A run without
`--years`, of every year at once, writes its step logs in `logs/` itself and
its record in `completed_steps.json`. The script reads it as one set, whose
years are those its CMOR files and time series cover so far; until it has
written any, it is not shown, and the script prints a line saying so. For each set it
records the `cmor-` steps the file lists, and the `cmor-` steps that have a log
but are not listed, which failed or are still running.

The file lists only steps that have finished, so it can't tell a running set
from one that stopped. The logs can: cmip7-prep writes to a step's log while
the step runs. For each set, the script records the step whose log was written
last and when, and whether the file lists it.

A case's cmip7prep chip is purple once the case has a validation report.
Clicking it gives the case's years, the years each cmip7-prep run was given,
such as `1850–1859, 1860–1869`, which the report doesn't say, the output
directory, a link to the report, which says what is missing or wrong, the
CMORization issue and the version directories of its files. Until there is a
report, the chip is not filled in, and its panel also shows how far each set
has got: the step whose log was written last and when. If that step isn't listed and its
log hasn't changed for two hours, `stale_log_hours` in `nird_progress.yaml`, the
page says it may have stopped.

A set of years counts as CMORized once it has finished every `cmor-` step that
any set of the same simulation has run. So a set in which one realm failed does
not count, even if that realm failed in every set. A realm that cmip7-prep has
never run, in any set, is not noticed. The script also records which version
directories, `vYYYYMMDD`, the CMORized files are in, along with the years in
each version directory.

cmip7-prep also writes a validation report, `cmor/validation_reports/index.html`
in the case's directory in `cmip7prep/`. That directory is not served on the web, so
the script copies each case's report next to `progress.json`, to
`validation/<case>/`, and the page links to the copy. On each run it copies only
the files that are new or have changed, by size and modification time, and
removes from the copy what the report no longer has. Since the copy is on the
web, only regular files of the `report_types` in `nird_progress.yaml`, such as
`.html`, `.js` and `.png`, are copied. Links and other files are left out, and
the run prints a note naming them. A report that can't be
copied, for example when the disk is full, leaves its case without a link and
prints a warning; the rest of the tracker is still updated.

#### cmor4cmip7 output

The web page shows how many years of each simulation cmor4cmip7 has CMORized,
and the directories its files are in. The script reads the variable and the
years of each file from the file's name, e.g.
`tos_tavg-u-hxy-sea_…_185001-185912.nc`, and a year counts as CMORized once
every variable has a file for it. It does not check the files themselves:
cmip7validate does, and writes a report for each of a simulation's version
directories to
`/nird/datalake/NS9560K/www/diagnostics/cmip7validate/NorESM3-<resolution>/<experiment>/<variant>/<version>/index.html`.
That directory is already on the web, so the script doesn't copy the reports: it
gives each case the path of each of its simulation's reports from the page's
directory, and the page links to them, newest first. Every case of the
simulation links to the same reports.

All the cases of a continued simulation share one cmor4cmip7 directory. The web
page therefore gives each case only the years from its own `RUN_STARTDATE` up to
the next case's `RUN_STARTDATE`.

#### Output size

Storage cost estimates the storage each run will need. The script therefore
measures how much space each case already takes up on NIRD, in GiB (2³⁰ bytes),
the binary unit NIRD's quotas use; Storage cost shows TiB. There are three parts.

- The history files are in each component's `hist/` directory.
- The CMORized files are those written by cmip7-prep and cmor4cmip7.
- The restart files are in `rest/`, one directory for each restart set, named
  after its date, e.g. `0101-01-01-00000`.

cmip7-prep's time series, the netCDF files it writes outside `cmor/`, are not
measured, since they are to be deleted.

For history and CMORized files, the script records the GiB per
simulated year, and Storage cost multiplies it by each run's member-years.
High-frequency and aerosol output take up more space: hf output more than
doubles the history output. So each member-year is costed at the rate of cases
that write the same extra output.

- The years a case has run have the case's own output. The years a member
  still has to run have its latest case's output. A member not started yet has
  the output of the run's latest case, or else what the spreadsheet's `Type of
  output` says, or else the base output only.
- The rate comes from the run's own cases with that output, else from its
  configuration's runs with it. With neither, it is the mean over the
  configuration's cases, whatever their output, and the value's tooltip says
  so. Other configurations aren't used, since they write other components.

Restarts are not kept for every year, so they are counted by set
instead: the script records the mean size of one set and the years between one
set and the next, from the sets' dates. Storage cost then counts, for each
member, one set for every so many years of the run, or a single set if the case
keeps only one, and multiplies by the size of a set. A set is larger with hf
output, since its history restart files hold more fields, so the size of a set
comes from cases with the same output, in the same way as for history. A member
with two outputs, such as historical's r1i1p1f1, shares its sets between them
by their years.

Measuring takes a long time, so a history or CMOR size that has
already been measured over at least five years, `storage_years` in
`nird_progress.yaml`, is kept from the previous
`progress.json`, as long as the issue's case is the same; a case whose name has
changed is measured again. cmip7-prep's CMOR files are the
exception: cmip7-prep writes them a realm at a time, so they are measured again
whenever cmip7-prep has worked on the case since the last run, as its record of
finished steps and its logs show. Restarts are measured on every run, since only the
files' sizes are read. To measure every case
again, for example after output on NIRD has been deleted or moved, or after a
change to the history output, run the script once with `--remeasure-storage`. These
sizes are the storage only: the cost comes from the timing files, which are read
again on every run.

#### Timing

The web page replaces the estimated cost and throughput with measured values
once a case has timing files. The script reads every `noresm_timing.*` file in
`/nird/datalake/NS9560K/noresm3/cases/<case>/<case>/timing`, gzipped or not.
Each file comes from one job, and gives the machine, the cost in core-hours per
simulated year, the throughput in simulated years per day, and the date the job
ended.

The timing files give the cost in pe-hours, which are core-hours on both Betzy
and Olivia. CIME counts every core of each node a job uses, whether or not the
job runs on all of them: 128 cores per node on Betzy and 256 on Olivia. The
tracker calls them core-hours throughout. The cores of the two machines differ,
so a case's cost on Betzy is not its cost on Olivia, and the page keeps the two
apart.

The script averages the case's jobs for each machine, giving a job that
simulated more years more weight. It also records the machine of the latest job, because the web page
costs the rest of the run on that machine. If the PE layout changes during a
run, the average mixes the old and new layouts, weighted by the years run with
each. The page plots each job's cost and throughput, so a change of layout shows
there.

#### Global means

The script reads the global annual value of each variable listed in
`global_means.yaml` for each case, using `global_means.py`. The file has four
lists, `atm`, `lnd`, `ocn` and `glc`, and each name may be in only one of them.
`nird_progress.py` keeps the years already read and saves each case's values;
`global_means.py` reads the history files.

The `atm` variables come from CAM's monthly history files in
`/nird/datalake/NS9560K/noresm3/cases/<case>/atm/hist`, named
`<case>.cam.h0a.YYYY-MM.nc`, or `<case>.cam.h0.YYYY-MM.nc`.

- Each file's global mean weights each column by its area, from the file's
  `area(ncol)`. A variable must be on `(time, ncol)`; one that isn't, or isn't
  in the files, is left out with a warning.
- A name can be a sum or difference of variables, such as `FSNT-FLNT`, the net
  radiation at the top of the model. Its global mean is the sum of its terms'
  global means, which equals the global mean of the formula because the mean is
  linear.
- A file is opened once for all the variables a year still needs, so adding
  several variables at once costs about as much as adding one.
- A year's mean weights each month by its days in the no-leap calendar.
- A year is read only once all twelve of its files are on NIRD.
- A name ending in `@` and a month, such as `ICEFRAC@Mar`, is that month's
  global mean each year rather than the annual mean. It is read once that
  month's file is on NIRD. The sea-ice fraction is listed for March and
  September, near the seasonal extremes of sea ice.

The `lnd` variables come from CLM's h0a history files in
`/nird/datalake/NS9560K/noresm3/cases/<case>/lnd/hist`, named
`<case>.clm2.h0a.YYYY-MM-DD-SSSSS.nc`.

- A file is named by the end of the time it averages, as its `time_bounds`
  show: a monthly file dated `0306-02-01-00000` averages January 306, and one
  dated `0307-01-01-00000` December 306.
- A variable must be on `(time, lndgrid)`. It is per m2 of land, so it is
  summed over each grid cell's land area: `area`, in km2, times `landfrac`.
  The grid has only land cells, but a coastal cell is partly ocean.
- Each land variable in `global_means.yaml` has `file_units`, the units CLM
  writes it in, which decide the conversion. A stock in kg m-2 or gC/m^2, such
  as `FATES_VEGC` or `TOTSOMC`, is given in PgC, and a flux in kg m-2 s-1 or
  gC/m^2/s, such as `FATES_GPP`, in PgC/yr, with a 365-day year. A flux in
  kgCO2/m2/s, such as `FCO2`, is given in PgC/yr too, by the molar masses of
  carbon and CO2. A file whose units differ from `file_units` is not read, and
  the variable is left out with a warning.
- `global_means.py` writes each land variable's formula from the same table it
  converts with, e.g. `Σ over land cells of FATES_VEGC (kg m-2) × area (km²) ×
  10⁶ m²/km² × landfrac × 10⁻¹² Pg/kg, in PgC`. It is recorded with the
  variable in `progress.json`, and the Lnd global integrals view shows it above
  the variable's charts.
- A year's value weights each file by the days it averages, from
  `time_bounds`, so monthly and yearly files are read the same way. A year is
  read once its files average all 365 days.

The `ocn` variables come from BLOM's yearly history files in
`/nird/datalake/NS9560K/noresm3/cases/<case>/ocn/hist`, named
`<case>.blom.hy.YYYY.nc`.

- A name is a variable on `(time)`, such as BLOM's own global averages `tempga`,
  `salnga`, `sstga` and `sssga`, averaged over the file's times.
- `amoc_26n_sv` is the AMOC at 26.5N in Sv: the overturning stream function
  `mmflxd` in the `atlantic_arctic_ocean` region, interpolated linearly to
  26.5N, then its maximum over depth.
- `drake_sv` is the volume transport `voltr` through the `drake_passage` section,
  in Sv. The yearly files have no `voltr` at present, so it is not in
  `global_means.yaml`.
- Both are mass fluxes in kg/s, turned into Sv with a seawater density of
  1025 kg/m3.
- The year is the one in the file's name.
- A case with no `ocn/hist` directory, such as an atmosphere-only one, has no
  ocean values.

The `glc` variables come from Greenland's yearly CISM history files in
`/nird/datalake/NS9560K/noresm3/cases/<case>/glc/hist`.

- A name ending in `_tavg`, such as `acab_applied_tavg`, is read from the
  annual averages, `<case>.cism.gris.h0a.YYYY.nc`, named by the year they
  average. CISM writes these only for the `_tavg` fields a case lists in
  `esm_history_vars`.
- Any other name is read from the instantaneous files,
  `<case>.cism.gris.h0i.YYYY-01-01.nc`. Each is written on 1 January, at the
  end of the year before, which is the year it gives. CISM also writes one when
  a run starts, with no `time_period_freq` attribute; it ends no year, and is
  left out.
- A name a case's files don't have is skipped without a warning. A case run
  with an older CISM, such as beta32, writes no h0a files, so it has no `_tavg`
  values.
- So the list starts with what the h0i files have: the ice areas and masses,
  and the total fluxes without `_tavg`. These fluxes are the values at the end
  of the year, not the year's average.
- A variable is read by its dimensions and units:
  - `thkmask` is the ice-covered area in km2: the cells with CISM's has-ice bit
    set, times the cell area.
  - A total on `(time)` in kg/s, such as `total_smb_flux_tavg`, is given in
    Gt/yr, with a 365-day year. One in kg, such as `imass`, is given in Gt, and
    one in m2, such as `iareag`, in km2.
  - A rate map on `(time, y1, x1)` in m/yr of ice, such as
    `acab_applied_tavg`, is integrated over the grid, times the density of ice,
    917 kg/m3, in Gt/yr. The cell area comes from the spacing of `x1` and `y1`.
    On a beta32 file, `acab_applied` integrated this way matches
    `total_smb_flux` to six figures.
  - Any other map, such as `thermal_forcing`, is the mean over the points with
    values.

For all four:

- The case's values are recorded as `globalMeans`, `{name: [[year, value],
  ...]}`. The atmosphere's are kept to six significant figures, and the
  land's, the ocean's and land ice's to eight, since the global mean salinity, about
  34.71 g/kg, changes by about 0.00001 g/kg from year to year. The variables,
  with their labels, units and realm, `atm`, `lnd`, `ocn` or `glc`, are recorded once
  as `globalMeans` at the top of `progress.json`.
- The figures each realm is kept to are recorded with the values, as
  `globalMeansDigits` in `progress.json` and `digits` in `global_means.json`.
  Values kept to fewer figures than `global_means.py` keeps now are read again
  on the next run. Values saved before the figures were recorded were kept to
  six.
- After each case, its means are also saved to `global_means.json`, next to
  `progress.json`, with the variables from `global_means.yaml`. A run that is
  stopped keeps what it has read there, although it doesn't update
  `progress.json`.
- At the end of the run, `global_means.json` is written once more with only
  this run's cases and the variables `global_means.yaml` lists now. So a
  variable added to or removed from `global_means.yaml` reaches it even when
  no case's means changed, and a case that is no longer tracked is dropped.
- The page reads `global_means.json` too, and its means replace those in
  `progress.json`. So while a run is going, the global integrals views fill in case
  by case when the page is reloaded. A case that isn't in the last
  `progress.json` shows only once the run has finished.
- A year in `global_means.json`, or in the last `progress.json`, is not read
  again, even with `--remeasure-storage`. So only a case's new years are read
  on each run. The first run reads every year of every case, which takes a
  while; it prints a line as it finishes each case.
- A year with a file that can't be read is left out with a warning, and is read
  again on the next run.

### `scheduler_template.html`

The JavaScript in the web page combines the runs in `index.html` with the cases
in `progress.json` each time the page is opened. The top of the tracker says
when `nird_progress.py` last wrote `progress.json`, in NIRD's local time, or in
bold red why the progress could not be read. The line under it says when the
spreadsheet the plan was built from was downloaded. The tracker first shows only
the runs that are waiting to start, in progress or completed, and a button
above the tables shows every run in the plan.

- A run's cases are those with the run's experiment, from their run scripts'
  directory, and resolution. The cases are grouped into members by their
  variant label.
- A member's years done are counted from its start to the latest model date of
  its cases. The start is the earliest `RUN_STARTDATE` in the run scripts of the
  member's cases, or the spreadsheet's start year if none of its run scripts
  sets one. When the two years differ, a bold red `⚠ start date error` appears
  under the case whose run script sets the start; clicking it shows both
  years. A case whose run script sets no `RUN_STARTDATE` is followed by a bold
  red `⚠ no RUN_STARTDATE` chip. A member counted from the spreadsheet's start year
  has a bold red note saying so in the Progress column. A member whose issue has the `completed` label
  counts as finished.
- A run's years done are the mean of its members' years done, over the members
  that have at least one case issue. A member with an issue but no output on
  NIRD yet counts as 0 years, and a finished member as all the run's years. A
  member is counted up to the run's years, so one that has run longer doesn't
  raise the mean. Members of the ensemble that have no issue yet are left out:
  the tracker shows how many members are going, e.g. `2 of 3 members going`,
  and CPU cost costs those members from the mean and the rest from the
  start.
- A case that continues an earlier case of the same member is shown underneath
  that case in the Issues column.
- A switch above the tables shows the tracker by MIP, a table for each MIP and
  resolution with a row for each run and member, as cases by experiment, a row for each case
  issue, or as charts of the
  atmosphere's, the land's, the ocean's or Greenland's annual values: Atm
  global integrals, Lnd global integrals, Ocn global integrals and Glc global
  integrals.
- The Cases by experiment view has a section for each kind of experiment, found by the
  experiment's name. A section is shown only when it has cases to show.
  - piControl, for names with `piControl`
  - historical, for names that start with `historical` or `esm-hist`
  - DAMIP, for names that start with `hist-`
  - 1pctCO2, for names that start with `1pct` or `esm-1pct`
  - abrupt, for names that start with `abrupt`
  - Flat10, for names with `flat10`
  - scenario, for names with `scen`
  - AMIP, for names that start with `amip`
  - piClim, for names that start with `piClim-`
  - Other, for the rest

  Within a section, LM comes before MM, and the experiments are otherwise in
  the sheet's order.
- The Cases by experiment view puts an experiment's cases together, member by member, in the
  order they continue each other. The experiment and the member are named on
  their first row only, and a line separates one member's cases from the next.
  Each row gives the member, the NorESM3 beta from the case name, the case
  name, the setup, the extra output, the owner, the issue, the model years the
  case covers and its progress. The resolution is given only in the case name.
  - The progress is the latest model date in the case's files, such as
    `at 2077-01-01`, with a percentage under it. The percentage is the share of
    the member's planned years from its start to that date. A completed case
    shows `completed`, and a case with no files on NIRD yet shows a yellow
    `no files yet`.
  - Every column but the case name has a fixed width. The case name takes the
    rest of the table's width, up to a table 1172 pixels wide, and a name too
    long for it ends in `…`. The member's planned last year goes under the
    case's years.
  - The setup is `Emis`, emission-driven, for an `esm-` experiment,
    `Atm` for an atmosphere-only one, and `Conc`,
    concentration-driven, otherwise.
  - The output column has a tag for each extra output the case writes: a blue
    `hf` for high-frequency output and a pink `aerosol` for the AeroCom aerosol
    output. A case with only the base output has a green `base` tag, and a case
    with no run script has none.
  - A case covers the years from its start year to the year before the next
    case's start year. The last case covers the years up to the last full model
    year on NIRD. A member that is not completed has its planned last year in
    brackets after its last case.
  - The view first shows only the members that are not completed. A checkbox
    shows the completed ones too.
  - Each case has a tick box. "Show only the selected cases" then shows only
    the ticked cases, completed or not, under their sections, and "Show all
    cases" goes back. The selection is kept while the page is open, not when it
    is opened again.
- The Atm, Lnd, Ocn and Glc global integrals views each plot each member's
  annual value of one of the variables in the `atm`, `lnd`, `ocn` or `glc`
  list of `global_means.yaml`, chosen from a list, by model year. Each view
  remembers its own choice while the page is open.
  - Each has a chart for each section of the Cases by experiment view, with a line for each
    member in its own colour.
  - A member's line joins the years each of its cases covers, as in the view by
    case, and breaks where a year is missing.
  - The axis labels have as many decimals as the step between ticks needs, so
    a small range such as 34.7104 to 34.7108 g/kg still reads clearly.
  - Hovering over a chart gives each member's value at that year, with one
    decimal more than the axis, and the case it comes from.
  - It shows every case, or only the cases ticked in the Cases by experiment view when any
    are ticked.
- A cmip7prep chip shows the years cmip7-prep has fully CMORized for the case,
  e.g. `#002 1–50`. If no years are finished yet, it shows the years cmip7-prep
  has started on. Clicking the chip opens a panel with the case's output
  directory and a link to the case's validation report, which says what is
  missing or wrong.
- Clicking a cmor4cmip7 chip opens a panel with the case's output directory,
  the version directories its files are in and links to cmip7validate's
  reports on the simulation, one for each version. The chip is purple once there
  is a report.
- Each run is costed from measured timings once there are any, separately for
  Olivia and Betzy. A run whose cases have timing files uses its own measured
  cost and throughput. Any other run uses the mean over all the cases of its
  configuration that have timing files. A configuration with no timing files at
  all keeps its estimate from `COSTS` in `build_scheduler.py`. A run is costed on
  the machine its most recent job ran on, from the end dates of the jobs in its
  cases' timing files, and on Olivia until its cases have timing files.
- High-frequency and aerosol output make a run slower and larger: hf costs up
  to about 20% more core-hours per simulated year. So a run's member-years are
  costed by the output written in them, in the same way as its storage (see
  "Output size"). Each output's cost and throughput come from the run's own
  cases with that output, else from its configuration's cases with it, else
  from all the run's cases, else from its configuration.
  - In the cost tables and the storage tables, a run with more than one member,
    or a member that writes more than one kind of output, has a row below its
    own for each member and output. historical has four: r1i1p1f1 with base
    output, r1i1p1f1 with hf and aerosol output, r2i1p1f1 and r3i1p1f1. The
    members not started yet share one row. In CPU cost the row gives its
    members, member-years, cost, throughput and core-hours, and in Storage cost
    its members, member-years and storage. The run's row is their sum.
  - A run with one member and one kind of output has one row, with a tag for
    its hf or aerosol output.
  - "Compute cost remaining" costs each run's years still to run by the output
    they will write.
- In Timings by experiment, a run has a line for each machine, member and
  output its cases write, from the timing files of those cases. Each line
  gives the member, the cases' issues and the output, as a `base`, `hf` or
  `aerosol` tag. historical has four lines on Olivia: r1i1p1f1 with base
  output from #010, r1i1p1f1 with hf and aerosol output from #026, r2i1p1f1
  from #020 and r3i1p1f1 from #021. A case with no timing files yet goes on
  the run's machine with its configuration's value.
- The page has two tabs for costs. CPU cost has Timings by experiment, the
  compute cost remaining, the cost tables and Cost by MIP. Storage cost has the
  History, Restarts and CMOR totals and the storage tables, which
  give each run's output in TiB. Both have a table for each MIP at each
  resolution, with the same runs.
- In both, a value measured from the run's own cases is in the usual colour. A
  value taken from its configuration, or from other runs with the same output,
  is an estimate, and is shown in blue-grey italics in a blue-grey pill. "Where
  the estimates come from", closed until opened, lists for each configuration
  the runs that supply the estimate and the runs that use it: in CPU cost for
  the cost and SYPD, and in Storage cost for the storage.
