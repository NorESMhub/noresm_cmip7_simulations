#!/bin/bash
set -e

#--- Experiment settings (case specific) ---
#
# NOTE: User namelist settings and xmlchange settings will still need to be
#       updated towards the end of this script, if they differ from default
#       settings.
#       Check settings for STOP_N and RESUBMIT, as these case specific settings
#       make no assumptions about how long the experiment should run.
#
# NOTE: This script includes atmospheric N2O evolution, which should only be
#       activate for the "r2i1p1f1" ensemble members. Make sure that this is
#       disabled if modifying for other experiments.
#
# NorESM version
noresm_ver="noresm3_0_beta32"
#
# case settings
resolution="ne16pg3_tn14_ais8gris4"
compset="NScen7hEsmGhgGaxg"
member_id="r2i1p1f1"
issue_id="048"
#
# usermods: select a valid option from cime_config/usermods_dirs/<usermods>
usermods="cmip7_historyhfaerocomGhgESM"
#
# run settings
run_type="hybrid"
start_time="2022-01-01"
#
# restart settings
refcase="nHistEsmGHGGaxg.LM.nor30b29a.r2i1p1f1.022.20261118"
ref_time="2022-01-01"
#
#--- machine-specific settings (default should be OK) ---
#
ovrwrt=""             # true if you want to overwrite . Not added at the moment...
startdir=$(pwd)
execscr=$0
project='nn9560k'
compiler='intel'
run_unsupported='no'  # set to "yes" if running untested compset
reserved_nodes='no'   # set to "yes" if the case is prioritized for running on reserved nodes
#
#--- end: case specific settings ---


# Machine-specific things
# Check for project:
if ! groups | grep -q "${project}"; then
    echo "You are not a member of ${project}, specify another one, check with cost or dusage commands"
    echo "Aborting..."
    exit 1
fi

machine=$(hostname -f | grep -oP '\.?[0-9]*\.\K[^.]*' | head -n 1)
echo "${machine}"
if [[ "${machine}" == "betzy" ]]; then
    workpath=${USERWORK}
elif [[ "${machine}" == "olivia" ]]; then
    workpath="/cluster/work/projects/${project}/${USER}"
else
    echo "Unrecognized machine ${machine}"
    echo "Aborting..."
    exit 1
fi

# On olivia, you might not have this directory right away
if [[ ! -d "${workpath}" && "${machine}" == "olivia" ]]; then
    mkdir -p "${workpath}"
    chmod go+r "${workpath}/"
fi

# Make source code live in work. If you want to keep it forever, change this to "/cluster/projects/${project}/${USER}/srcs"
srcs="${workpath}/srcs"
echo "Source code will go into ${srcs}"
if [[ ! -d "${srcs}" ]]; then
    mkdir -p "${srcs}"
    echo "made srcs"
fi

# Set path to cases
casesdir="${workpath}/noresm"
if [[ ! -d "${casesdir}" ]]; then
    mkdir -p "${casesdir}"
    echo "made ${casesdir}"
fi

# Get python version
pver=$(python --version 2>&1 | grep -oP 'Python\s\K.*')
IFS="." read -r -a pva <<< "${pver}"
pvma="${pva[0]}"
pvmi="${pva[1]}"
pybad=""
if [ "${pvma}" -lt "3" ]; then
    pybad="true"
elif [ "${pvmi}" -lt "10" ]; then
    pybad="true"
fi
echo "Python version is bad: ${pybad}"
if [[ "${pybad}" ]]; then
    echo "Loading modules:"
    if [[ "${machine}" == "betzy" ]]; then
        module --force purge
        module load StdEnv Python/3.14.2-GCCcore-15.2.0
    else # we have already checked for the machines
        module --force purge
        module load init-NRIS EESSI/2026.06 Python/3.14.2-GCCcore-15.2.0
    fi
    module list
    python --version
fi

# NorESM source-code settings:
noresm_remote="NorESMhub"
echo "Noresm version: ${noresm_ver}"
noresm_mv=$(echo "${noresm_ver}" | grep -oP 'noresm[0-3]')
echo "Noresm major version: ${noresm_mv}"
if [[ "${noresm_mv}" != "noresm3" && "${noresm_mv}" != "noresm2" ]]; then
    echo "Unrecognized major version of noresm (tag, major version): ${noresm_ver}, ${noresm_mv}"
    echo "Aborting..."
    exit 2
fi

noresm_dir="${srcs}/${noresm_ver}"
if [[ -d "${noresm_dir}" ]]; then
    cd "${noresm_dir}"
    tmp=$(git describe)
    if [[ "${tmp}" != "${noresm_ver}" ]]; then
        echo "${noresm_dir} exists, but tag ${tmp} is not what is requested: ${noresm_ver}"
        echo "Aborting..."
        exit 3
    fi
    cd "${startdir}"
else
    echo "Cloning out ${noresm_ver} into ${noresm_dir}"
    cd "${srcs}"
    git clone "https://github.com/${noresm_remote}/NorESM" "${noresm_ver}"
    cd "${noresm_ver}"
    git checkout "${noresm_ver}"
    if [[ "${noresm_mv}" == "noresm3" ]]; then
        ./bin/git-fleximod update
    elif [[ "${noresm_mv}" == "noresm2" ]]; then
        ./manage_externals/checkout_externals
    fi
    cd "${startdir}"
fi

# Case settings:
if [[ "${resolution%%_*}" == "ne16pg3" ]]; then
    res_str="LM"
elif [[ "${resolution%%_*}" == "ne30pg3" ]]; then
    res_str="MM"
else
    res_str=$resolution
fi
noresm_ver_label="${noresm_ver##*_}"
#casename="${compset}.LM.nor30b27.${USER}.$(date +"%Y%m%d")"
casename="${compset}.${res_str}.${noresm_ver_label}.${member_id}.${issue_id}.$(date +"%Y%m%d")"
casepath="${casesdir}/${casename}"

if [[ -d "${casepath}" ]]; then
    echo "${casepath} exists, set overwrite to true"
    exit 4
fi

cd "${srcs}/${noresm_ver}/cime/scripts"
echo "=== Creating new case ==="
cn_args=" --case ${casepath} --compset ${compset} --res ${resolution}"
cn_args="${cn_args} --project ${project}"
cn_args="${cn_args} --machine ${machine}"
cn_args="${cn_args} --compiler ${compiler}"
if [[ "${machine}" == "betzy" ]]; then
    cn_args="${cn_args} --pecount X1"
fi
if [[ "${run_unsupported}" == "yes" ]]; then
    cn_args="${cn_args} --run-unsupported"
fi
if [[ "${usermods}" != "" ]]; then
    cn_args="${cn_args} --user-mods-dir ${noresm_dir}/cime_config/usermods_dirs/${usermods}"
fi
if [[ "${reserved_nodes}" == "yes" ]]; then
    cn_args="${cn_args} --queue cmip7"
fi
./create_newcase ${cn_args}

cd "${casepath}"
./xmlchange RUN_TYPE="${run_type}"
./xmlchange RUN_STARTDATE="${start_time}"
./xmlchange RUN_REFCASE="${refcase}"
./xmlchange RUN_REFDATE="${ref_time}"
# You do not need this line for hybrid run
./xmlchange DRV_RESTART_POINTER="rpointer.cpl.${ref_time}-00000"
./xmlchange GET_REFCASE=TRUE # this one is because we are copying files later into RUNDIR
./xmlchange RUN_REFDIR="/cluster/projects/nn9560k/CMIP7_restarts/${refcase}/rest/${ref_time}-00000"
./xmlchange STOP_OPTION=nyears
./xmlchange STOP_N=10
./xmlchange REST_N=2
./xmlchange REST_OPTION=nyears
./xmlchange RESUBMIT=6 # if you want to run 20 days in 10 days chunks this should be 1.
./xmlchange --subgroup case.run JOB_WALLCLOCK_TIME=36:40:00
# For a long run set this to 01:20:00
./xmlchange --subgroup case.st_archive JOB_WALLCLOCK_TIME=02:30:00
# For a long run set this to 06:20:00
./xmlchange --subgroup case.compress JOB_WALLCLOCK_TIME=04:20:00
./case.setup

# Changes to user_nl_* files go here.

## NOTE: This setting should only be used for the "r2i1p1f1" ensemble member.
./xmlchange HAMOCC_N2O_NHIST=TRUE


./pelayout
./preview_namelists
./check_input_data

# Update README.case with source code information:
if [[ "${noresm_mv}" == "noresm3" ]]; then
    cd "$(./xmlquery --value SRCROOT)"
    gdout=$(git describe)
    gsout=$(git status)
    gfmout=$(./bin/git-fleximod status)
    cd "${casepath}"
    echo "${gdout}" >> README.case
    echo "${gsout}" >> README.case
    echo "${gfmout}" >> README.case
fi

# Here should come: ./case.build and ./case.submit
cd "${casepath}"
./case.build
#./case.submit
