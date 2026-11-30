#!/bin/bash
set -e

module purge
module load NRIS/Login
module load Python/3.12.3-GCCcore-13.3.0 

# Machine-specific things
ovrwrt=""  # true if you want to overwrite . Not added at the moment...
startdir=$(pwd)
execscr=$0 
project='nn9560k'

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
casesdir="/cluster/projects/${project}/${USER}/NorESM/cases" 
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
noresm_ver="noresm3_0_beta29a"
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

# Case settings
resolution="ne16pg3_tn14_ais8gris4" 
casename="NFlat10revGHGGaxg.LM.nor30b29a.034.$(date +"%Y%m%d")"
casepath="${casesdir}/${casename}"
compset="N1850EsmGhgGaxg"
refcase="NFlat10zecGHGGaxg.LM.nor30b29a.027.20261120"
refyear="0201"

if [[ -d "${casepath}" ]]; then
    echo "${casepath} exists, set overwrite to true"
    exit 4
fi

cd "${srcs}/${noresm_ver}/cime/scripts"
./create_newcase --case "${casepath}" --compset "${compset}" --res "${resolution}" \
    --project "${project}" --machine "${machine}" --compiler intel \
    --user-mods-dir "${noresm_dir}/cime_config/usermods_dirs/cmip7_historybaseGhgESM" \
    --queue cmip7 # PLEASE NOTE Only for simulations running on reserved nodes!

cd "${casepath}"
#./xmlchange NTASKS_OCN=500   #Default in beta28
./xmlchange RUN_TYPE=hybrid 
./xmlchange RUN_STARTDATE=0201-01-01
./xmlchange RUN_REFCASE="${refcase}"
./xmlchange RUN_REFDATE="${refyear}-01-01"
# You do not need this line for hybrid run
#./xmlchange DRV_RESTART_POINTER="rpointer.cpl.${refyear}-01-01-00000"
./xmlchange GET_REFCASE=TRUE # this one is because we are symlinking files later into RUNDIR
./xmlchange RUN_REFDIR=/cluster/work/projects/nn9560k/tjiputra/archive/${refcase}/rest/${refyear}-01-01-00000/
./xmlchange STOP_OPTION=nyears
./xmlchange STOP_N=10
./xmlchange REST_N=5
./xmlchange REST_OPTION=nyears
./xmlchange RESUBMIT=11 # if you want to run 20 days in 10 days chunks this should be 1.
./xmlchange --subgroup case.run JOB_WALLCLOCK_TIME=18:40:00
# For a long run set this to 01:20:00
./xmlchange --subgroup case.st_archive JOB_WALLCLOCK_TIME=01:30:00
# For a long run set this to 06:20:00
./xmlchange --subgroup case.compress JOB_WALLCLOCK_TIME=04:20:00
./case.setup

cat <<EOF >> user_nl_cam
 co2_readflux_fuel              = .true.
 co2flux_fuel_datafile          = '/cluster/work/projects/nn9560k/inputdata/atm/cam/ggas/emissions-cmip7_CO2_anthro_surface_CMIP_flat10-rev_020001-050012_0.5x0.5_c20261109.nc'
 co2flux_fuel_meshfile          = '/cluster/work/projects/nn9560k/inputdata/share/meshes/0.5x0.5_ESMFmesh_c20260714.nc'
 co2flux_fuel_taxmode           = 'extend'
 co2flux_fuel_tintalgo          = 'nearest'
 co2flux_fuel_year_align        = 201
 co2flux_fuel_year_first        = 201
 co2flux_fuel_year_last         = 500
EOF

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
