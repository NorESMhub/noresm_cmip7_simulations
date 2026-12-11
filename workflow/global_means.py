"""Global annual values of model output, for the tracker's global integrals views.

The variables are listed in global_means.yaml, next to this module, with one list for each
realm in REALMS. Each realm reads its own history files in a case's directory:

  atm  CAM's monthly files, <case>.cam.h0a.YYYY-MM.nc in atm/hist: each column weighted by its
       area, and each month by its days, or one month of each year, such as ICEFRAC@Mar.
  lnd  CLM's h0a files, <case>.clm2.h0a.YYYY-MM-DD-SSSSS.nc in lnd/hist: each variable summed
       over the land area of the grid cells, and each file weighted by the days it averages.
  ocn  BLOM's yearly files, <case>.blom.hy.YYYY.nc in ocn/hist: BLOM's own global averages,
       and quantities computed from its diagnostics, such as the AMOC at 26.5N.
  glc  CISM's yearly files for Greenland in glc/hist, <case>.cism.gris.h0a.YYYY.nc for the time
       averages and <case>.cism.gris.h0i.YYYY-01-01.nc for the rest: its totals, its rate maps
       integrated over the grid, the ice-covered area, and other maps averaged.

A case's values are {name: [[year, value], ...]}, to each realm's significant figures. Years
read before can be passed in, and are not read again, unless they were kept to fewer figures.

netCDF4 and numpy read the history files, and yaml reads global_means.yaml. missing_packages()
says which of them can't be imported.
"""

import collections
import os
import re

try:
    import netCDF4
except ImportError:
    netCDF4 = None
try:
    import numpy
except ImportError:
    numpy = None
try:
    import yaml
except ImportError:
    yaml = None

# The variables to read, next to this module.
VARIABLES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "global_means.yaml")


def missing_packages():
    """The names of the packages needed to read the variables and the history files that can't
    be imported; empty if all can."""
    return [p for p, m in (("netCDF4", netCDF4), ("numpy", numpy), ("yaml", yaml)) if m is None]


def series(kept, names):
    """{name: [[year, value], ...]} from kept, {name: {year: value}}, for the names in it."""
    return {n: [[y, v] for y, v in sorted(kept[n].items())] for n in names if kept.get(n)}


# The atmosphere: CAM's monthly mean history files, <case>.cam.h0a.YYYY-MM.nc, or
# <case>.cam.h0.YYYY-MM.nc. The date is the month the file averages.
MONTHLY_ATM_FILE = re.compile(r"\.cam\.h0a?\.(\d{4})-(\d{2})\.nc$")

# The days in each month of the model's no-leap calendar, which weight each month in its
# year's mean.
MONTH_DAYS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)

# The significant figures the atmosphere's values are kept to, so a small quantity such as a
# flux keeps its value.
ATM_DIGITS = 6

# A name in the atm list: a history variable, or a sum or difference of them such as FSNT-FLNT.
FORMULA = re.compile(r"\w+(?:[+-]\w+)*")

# A name may end in @ and a month, such as ICEFRAC@Mar, for that month's global mean each year
# rather than the annual mean.
MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
ATM_NAME = re.compile(FORMULA.pattern + r"(?:@(?:" + "|".join(MONTH_NAMES) + "))?")


def atm_month(name):
    """(formula, month): the formula a name in the atm list reads, and the month, 1 to 12, it
    is read for, or None for the annual mean, e.g. "ICEFRAC@Mar" gives ("ICEFRAC", 3)."""
    formula, _, month = name.partition("@")
    return formula, MONTH_NAMES.index(month) + 1 if month else None


def formula_terms(name):
    """[(sign, variable)]: the history variables a name adds or subtracts, e.g. "FSNT-FLNT"
    gives [(1, "FSNT"), (-1, "FLNT")]."""
    return [(-1 if sign == "-" else 1, var) for sign, var in re.findall(r"([+-]?)(\w+)", name)]


def monthly_atm_means(path, names):
    """{name: global mean} in one monthly CAM history file, each column weighted by its area,
    from the file's area(ncol). A file with more than one time is averaged over them. A name
    such as FSNT-FLNT is the sum of its terms' global means, since the mean is linear. A name
    with a term that is not in the file, or not on (time, ncol), is left out."""
    with netCDF4.Dataset(path) as nc:
        area = nc.variables["area"][:]
        term_means = {}

        def term_mean(term):
            if term not in term_means:
                var = nc.variables.get(term)
                if var is None or var.dimensions[-1:] != ("ncol",) or len(var.dimensions) != 2:
                    term_means[term] = None
                else:
                    column = var[:].reshape(-1, area.size).mean(axis=0)
                    term_means[term] = float((column * area).sum() / area.sum())
            return term_means[term]

        means = {}
        for name in names:
            parts = [(sign, term_mean(term)) for sign, term in formula_terms(name)]
            if all(mean is not None for _, mean in parts):
                means[name] = sum(sign * mean for sign, mean in parts)
    return means


def annual_atm_means(directory, names, kept, warn):
    """{name: [[year, mean], ...]}: each variable's global annual mean for each year that has
    all twelve monthly history files, each month weighted by its days. A name ending in a
    month, such as ICEFRAC@Mar, is that month's global mean instead, for each year that has
    its file. A year in kept, {name: {year: mean}} from the last run, is not read again. A
    year with a file that can't be read is left out, and so is a variable the files don't
    have; warn(message) is called for each.

    directory: the case's atm/hist directory."""
    months = {}
    for name in os.listdir(directory):
        if m := MONTHLY_ATM_FILE.search(name):
            months.setdefault(int(m.group(1)), {})[int(m.group(2))] = name
    means = {n: dict(kept.get(n, {})) for n in names}
    absent = set()
    for year, files in sorted(months.items()):
        needed = [n for n in names if year not in means[n] and n not in absent]
        full_year = set(files) == set(range(1, 13))
        annual = [n for n in needed if atm_month(n)[1] is None and full_year]
        monthly = [n for n in needed if atm_month(n)[1] in files]
        if not annual and not monthly:
            continue
        totals = {n: [] for n in annual}
        values = {}
        try:
            for month, name in files.items():
                here = annual + [n for n in monthly if atm_month(n)[1] == month]
                if not here:
                    continue
                file_means = monthly_atm_means(os.path.join(directory, name),
                                               {atm_month(n)[0] for n in here})
                for n in here:
                    mean = file_means.get(atm_month(n)[0])
                    if mean is None:
                        continue
                    if n in totals:
                        totals[n].append(MONTH_DAYS[month - 1] * mean)
                    else:
                        values[n] = mean
        except (OSError, RuntimeError, KeyError, ValueError, IndexError) as e:
            warn(f"year {year}'s monthly history files could not be read: {e}")
            continue
        for n, parts in totals.items():
            if len(parts) == 12:
                values[n] = sum(parts) / sum(MONTH_DAYS)
        for n in annual + monthly:
            if n in values:
                means[n][year] = float(f"{values[n]:.{ATM_DIGITS}g}")
            else:
                absent.add(n)
    if absent:
        warn(", ".join(sorted(absent)) + (" is" if len(absent) == 1 else " are")
             + " not on (time, ncol) in its monthly history files, so left out")
    return {n: [[y, means[n][y]] for y in sorted(means[n])] for n in names if means[n]}


# The ocean: BLOM's yearly mean history files, <case>.blom.hy.YYYY.nc. The date is the year the
# file averages.
YEARLY_OCN_FILE = re.compile(r"\.blom\.hy\.(\d{4})\.nc$")

# The significant figures the ocean's values are kept to. The global mean salinity is about
# 34.71 g/kg and changes by about 1e-5 g/kg from year to year, which six figures would lose.
OCN_DIGITS = 8

# The ocean quantities computed from BLOM's diagnostics: the AMOC at 26.5N, the maximum over
# depth of the overturning stream function mmflxd in the Atlantic, and the volume transport
# voltr through the Drake Passage. Both are mass fluxes in kg/s, given in Sv with seawater's
# density.
RHO_SEAWATER = 1025.0
AMOC_LAT = 26.5
AMOC_REGION = "atlantic_arctic_ocean"
DRAKE_SECTION = "drake_passage"


def blom_names(nc, name):
    """The names in a BLOM name variable, such as region or section, as stripped strings."""
    values = numpy.ma.getdata(nc.variables[name][:])
    if values.dtype.kind == "S" and values.ndim == 2:
        values = netCDF4.chartostring(values)
    return [(v.decode() if isinstance(v, bytes) else str(v)).strip() for v in numpy.atleast_1d(values)]


def amoc_sv(nc):
    """The AMOC at AMOC_LAT in Sv: the overturning stream function mmflxd in AMOC_REGION,
    interpolated linearly to the latitude, its maximum over depth, averaged over the file's
    times."""
    regions = blom_names(nc, "region")
    if AMOC_REGION not in regions:
        raise LookupError(f"the region {AMOC_REGION} is not in mmflxd's regions")
    var = nc.variables["mmflxd"]
    dims = var.dimensions
    psi = numpy.ma.masked_invalid(numpy.ma.take(var[:], regions.index(AMOC_REGION), axis=dims.index("region")))
    dims = tuple(d for d in dims if d != "region")
    lat = numpy.asarray(nc.variables["lat"][:], dtype=float)
    if lat[0] > lat[-1]:
        lat = lat[::-1]
        psi = numpy.flip(psi, axis=dims.index("lat"))
    if not lat[0] <= AMOC_LAT <= lat[-1]:
        raise LookupError(f"{AMOC_LAT}N is outside mmflxd's latitudes")
    j = min(int(numpy.searchsorted(lat, AMOC_LAT, side="right")) - 1, lat.size - 2)
    w = (AMOC_LAT - lat[j]) / (lat[j + 1] - lat[j])
    axis = dims.index("lat")
    at_lat = (1 - w) * numpy.ma.take(psi, j, axis=axis) + w * numpy.ma.take(psi, j + 1, axis=axis)
    dims = tuple(d for d in dims if d != "lat")
    strength = at_lat.max(axis=dims.index("depth"))
    if numpy.ma.count(strength) == 0:
        raise LookupError(f"mmflxd has no values at {AMOC_LAT}N")
    return float(strength.mean()) / RHO_SEAWATER / 1e6


def drake_sv(nc):
    """The volume transport voltr through DRAKE_SECTION in Sv, averaged over the file's times."""
    sections = blom_names(nc, "section")
    if DRAKE_SECTION not in sections:
        raise LookupError(f"the section {DRAKE_SECTION} is not in voltr's sections")
    var = nc.variables["voltr"]
    transport = numpy.ma.take(var[:], sections.index(DRAKE_SECTION), axis=var.dimensions.index("section"))
    return float(numpy.ma.masked_invalid(transport).mean()) / RHO_SEAWATER / 1e6


# The ocean quantities computed from BLOM's diagnostics, by their names in global_means.yaml,
# with the variable each needs.
OCN_COMPUTED = {"amoc_26n_sv": ("mmflxd", amoc_sv), "drake_sv": ("voltr", drake_sv)}


def yearly_ocn_means(path, names):
    """({name: value}, {name: why it's left out}) for one yearly BLOM history file. A name is
    one of OCN_COMPUTED, or a variable on (time), such as BLOM's global average tempga, which is
    averaged over the file's times."""
    values, missing = {}, {}
    with netCDF4.Dataset(path) as nc:
        for name in names:
            if name in OCN_COMPUTED:
                needs, compute = OCN_COMPUTED[name]
                if needs not in nc.variables:
                    missing[name] = f"{needs} is not in its yearly history files"
                    continue
                try:
                    values[name] = compute(nc)
                except LookupError as e:
                    missing[name] = str(e)
                continue
            var = nc.variables.get(name)
            if var is None or var.dimensions != ("time",):
                missing[name] = "it is not on (time) in its yearly history files"
                continue
            values[name] = float(numpy.ma.masked_invalid(var[:]).mean())
    return values, missing


def annual_ocn_means(directory, names, kept, warn):
    """{name: [[year, value], ...]}: each ocean quantity for each year that has a yearly BLOM
    history file. A year in kept, {name: {year: value}} from the last run, is not read again. A
    year with a file that can't be read is left out, and so is a quantity the files don't have;
    warn(message) is called for each.

    directory: the case's ocn/hist directory."""
    years = {}
    for name in os.listdir(directory):
        if m := YEARLY_OCN_FILE.search(name):
            years[int(m.group(1))] = name
    means = {n: dict(kept.get(n, {})) for n in names}
    absent = {}
    for year, name in sorted(years.items()):
        needed = [n for n in names if year not in means[n] and n not in absent]
        if not needed:
            continue
        try:
            values, missing = yearly_ocn_means(os.path.join(directory, name), needed)
        except (OSError, RuntimeError, KeyError, ValueError, IndexError) as e:
            warn(f"year {year}'s yearly ocean history file could not be read: {e}")
            continue
        for n, value in values.items():
            if numpy.isfinite(value):
                means[n][year] = float(f"{value:.{OCN_DIGITS}g}")
        absent.update(missing)
    for n, why in sorted(absent.items()):
        warn(f"{n} is left out: {why}")
    return {n: [[y, means[n][y]] for y in sorted(means[n])] for n in names if means[n]}


# Land ice: CISM's yearly history files for Greenland, in two streams. A variable whose name ends
# in _tavg, such as acab_applied_tavg, is in the annual averages, <case>.cism.gris.h0a.YYYY.nc,
# named by the year they average. Any other is in the instantaneous files,
# <case>.cism.gris.h0i.YYYY-01-01.nc, written on 1 January at the end of the year before. CISM
# also writes an h0i file when a run starts, with no time_period_freq attribute, which ends no
# year.
ICE_SHEET = "gris"
GLC_FILES = {"h0a": (re.compile(r"\.cism[^.]*\." + ICE_SHEET + r"\.h0a\.(\d{4,})\.nc$"), 0),
             "h0i": (re.compile(r"\.cism[^.]*\." + ICE_SHEET + r"\.h0i\.(\d{4,})-01-01\.nc$"), -1)}


def glc_stream(name):
    """The CISM history stream with a variable: h0a for a time average, h0i for any other."""
    return "h0a" if name.endswith("_tavg") else "h0i"

# The significant figures land ice's values are kept to. The ice-covered area is about 1.7e6 km2
# and changes by a few grid cells of 16 km2 from year to year.
GLC_DIGITS = 8

# A rate map in m/yr of ice is integrated over the grid to a mass flux in Gt/yr with the density
# of ice, CESM's SHR_CONST_RHOICE; a total in kg/s is given in Gt/yr too. The model's calendar
# has no leap years.
RHO_ICE = 917.0
SECONDS_PER_YEAR = 365 * 86400
RATE_UNITS = {"meter/year", "m/yr", "m/year", "m year-1", "m a-1"}

# A total on (time) is given in Gt/yr if it is a flux in kg/s, in Gt if a mass in kg, such as
# imass, and in km2 if an area in m2, such as iareag; any other as it is.
GLC_TOTAL_FACTOR = {"kg/s": SECONDS_PER_YEAR / 1e12, "kg": 1e-12, "m2": 1e-6}

# The variable whose value is the ice-covered area, in km2: the cells whose mask has CISM's
# has-ice bit, GLIDE_MASK_HAS_ICE, set.
ICE_AREA = "thkmask"
GLIDE_MASK_HAS_ICE = 1


def glc_value(nc, name):
    """One CISM variable's value in an open history file, averaged over the file's times, or
    None if the variable has no values. By the variable's dimensions and units:

      thkmask                    the ice-covered area in km2
      on (time), in kg/s         the total in Gt/yr, such as total_smb_flux_tavg
      on (time), in kg or m2     the total in Gt or km2, such as imass or iareag
      on (time)                  its value
      on (time, y1, x1), m/yr    the integral over the grid in Gt/yr, such as acab_applied_tavg
      on (..., y1, x1)           the mean over the points with values, such as thermal_forcing

    Raises LookupError for a variable on other dimensions."""
    var = nc.variables[name]
    dims = var.dimensions
    if dims[-2:] == ("y1", "x1"):
        x = numpy.asarray(nc.variables["x1"][:], dtype=float)
        y = numpy.asarray(nc.variables["y1"][:], dtype=float)
        cell_area = abs(x[1] - x[0]) * abs(y[1] - y[0])
    if name == ICE_AREA and dims[-2:] == ("y1", "x1"):
        mask = numpy.ma.filled(var[:], 0).astype(int)
        cells = ((mask & GLIDE_MASK_HAS_ICE) != 0).reshape(-1, mask.shape[-2] * mask.shape[-1]).sum(axis=1)
        return float(cells.mean()) * cell_area / 1e6
    data = numpy.ma.masked_invalid(numpy.ma.asarray(var[:], dtype=float))
    if numpy.ma.count(data) == 0:
        return None
    units = str(getattr(var, "units", "")).strip()
    if dims == ("time",):
        return float(data.mean()) * GLC_TOTAL_FACTOR.get(units, 1.0)
    if dims == ("time", "y1", "x1") and units in RATE_UNITS:
        per_time = data.reshape(data.shape[0], -1).sum(axis=1)
        return float(per_time.mean()) * cell_area * RHO_ICE / 1e12
    if dims[-2:] == ("y1", "x1"):
        return float(data.mean())
    raise LookupError(f"it is on ({', '.join(dims)}), not on (time) or a grid (y1, x1)")


def yearly_glc_values(path, names, stream, first):
    """({name: value}, {name: why it's left out}) for one CISM history file of the stream, h0a
    or h0i, or None if it is the h0i file CISM writes when a run starts. The reason is None for
    a variable that is not in the file, since CISM writes only the variables a case asks for.

    first: whether it is the case's earliest file of the stream."""
    values, missing = {}, {}
    with netCDF4.Dataset(path) as nc:
        if stream == "h0i" and first and "time_period_freq" not in nc.ncattrs():
            return None
        for name in names:
            if name not in nc.variables:
                missing[name] = None
                continue
            try:
                value = glc_value(nc, name)
            except LookupError as e:
                missing[name] = str(e)
                continue
            if value is not None:
                values[name] = value
    return values, missing


def annual_glc_means(directory, names, kept, warn):
    """{name: [[year, value], ...]}: each land-ice quantity for each year that has a CISM history
    file of its stream, glc_stream(name). A year in kept, {name: {year: value}} from the last
    run, is not read again. A year with a file that can't be read is left out, and so is a
    quantity the files don't have; warn(message) is called for each. A stream with no files,
    such as h0a in a case that writes no time averages, gives nothing.

    directory: the case's glc/hist directory."""
    files = {stream: {} for stream in GLC_FILES}
    for name in os.listdir(directory):
        for stream, (pattern, offset) in GLC_FILES.items():
            if m := pattern.search(name):
                files[stream][int(m.group(1)) + offset] = name
    means = {n: dict(kept.get(n, {})) for n in names}
    absent = {}
    for stream, years in files.items():
        for year, name in sorted(years.items()):
            needed = [n for n in names if glc_stream(n) == stream and year not in means[n]
                      and n not in absent]
            if not needed:
                continue
            try:
                read = yearly_glc_values(os.path.join(directory, name), needed, stream, year == min(years))
            except (OSError, RuntimeError, KeyError, ValueError, IndexError) as e:
                warn(f"year {year}'s CISM {stream} file could not be read: {e}")
                continue
            if read is None:
                continue
            values, missing = read
            for n, value in values.items():
                if numpy.isfinite(value):
                    means[n][year] = float(f"{value:.{GLC_DIGITS}g}")
            absent.update(missing)
    for n, why in sorted(absent.items()):
        if why:
            warn(f"{n} is left out: {why}")
    return {n: [[y, means[n][y]] for y in sorted(means[n])] for n in names if means[n]}


# Land: CLM's h0a history files, <case>.clm2.h0a.YYYY-MM-DD-SSSSS.nc. A file is named by the end
# of the time it averages, so a monthly file dated 0306-02-01-00000 averages January 306, and one
# dated 0307-01-01-00000 averages December 306.
LND_FILE = re.compile(r"\.clm2\.h0a\.(\d{4,})-(\d{2})-(\d{2})-(\d{5})\.nc$")

# The significant figures land's values are kept to. Soil carbon is about 1.5e3 PgC and changes
# by a fraction of a PgC from year to year.
LND_DIGITS = 8

# The days in the model's no-leap year: a year's value is read once its files average all of them.
YEAR_DAYS = 365

# A land variable is per m2 of land, so it is summed over the land area of each grid cell, its
# area in km2 times its land fraction, and given in PgC, or PgC/yr for a flux, by the units CLM
# writes it in, its file_units in global_means.yaml. A flux in kg of CO2 is given in kg of carbon,
# by the molar masses of carbon and CO2.
#   LND_MASS:  each mass unit, with its factor to Pg and how a formula writes that factor
#   LND_UNITS: each of CLM's units, as (mass unit, whether it is per second, whether it is CO2)
C_PER_CO2 = 12.011 / 44.0095
LND_MASS = {"kg": (1e-12, "10⁻¹² Pg/kg"), "g": (1e-15, "10⁻¹⁵ Pg/g")}
LND_UNITS = {
    "kg m-2": ("kg", False, False), "kg/m2": ("kg", False, False),
    "kgC/m2": ("kg", False, False), "kgC/m^2": ("kg", False, False),
    "g m-2": ("g", False, False), "g/m2": ("g", False, False),
    "gC/m2": ("g", False, False), "gC/m^2": ("g", False, False),
    "kg m-2 s-1": ("kg", True, False), "kg/m2/s": ("kg", True, False),
    "kgC/m2/s": ("kg", True, False), "kgC/m^2/s": ("kg", True, False),
    "g m-2 s-1": ("g", True, False), "gC/m2/s": ("g", True, False), "gC/m^2/s": ("g", True, False),
    "kgCO2/m2/s": ("kg", True, True),
}


def lnd_factor(file_units):
    """The factor from a sum, over the land area in m2, of a variable in CLM's file_units to
    PgC, or PgC/yr for a flux."""
    mass, per_second, co2 = LND_UNITS[file_units]
    return LND_MASS[mass][0] * (SECONDS_PER_YEAR if per_second else 1) * (C_PER_CO2 if co2 else 1)


def lnd_units(file_units):
    """What a variable in CLM's file_units is given in: PgC, or PgC/yr for a flux."""
    return "PgC/yr" if LND_UNITS[file_units][1] else "PgC"


def lnd_formula(name, file_units):
    """The formula a land variable's annual total is computed by, as the page shows it, e.g.
    "Σ over land cells of FATES_VEGC (kg m-2) × area (km²) × 10⁶ m²/km² × landfrac
    × 10⁻¹² Pg/kg, in PgC"."""
    mass, per_second, co2 = LND_UNITS[file_units]
    parts = [f"Σ over land cells of {name} ({file_units})", "area (km²)", "10⁶ m²/km²", "landfrac"]
    if per_second:
        parts.append(f"{SECONDS_PER_YEAR:,} s/yr")
    parts.append(LND_MASS[mass][1])
    if co2:
        parts.append("12.011/44.0095 kgC/kgCO2")
    return " × ".join(parts) + f", in {lnd_units(file_units)}"


def lnd_file_year(match):
    """The year a CLM h0a file averages, from its name's date, the end of the time it averages:
    0306-02-01-00000 gives 306, and 0307-01-01-00000 gives 306 too."""
    year, month, day, seconds = (int(g) for g in match.groups())
    return year - 1 if (month, day, seconds) == (1, 1, 0) else year


def lnd_file_totals(path, names, file_units):
    """(days, {name: total × days}, {name: why it's left out}) for one CLM h0a file: the days
    the file averages, from time_bounds, and each variable's sum over the land area of the grid
    cells, area × landfrac, in PgC or PgC/yr, times the days each of its times averages. A
    variable must be on (time, lndgrid), in its units in file_units, {name: units}, so that
    its formula on the page is the one used."""
    totals, missing = {}, {}
    with netCDF4.Dataset(path) as nc:
        bounds = numpy.asarray(nc.variables["time_bounds"][:], dtype=float).reshape(-1, 2)
        days = bounds[:, 1] - bounds[:, 0]
        land_m2 = (numpy.ma.filled(numpy.ma.asarray(nc.variables["area"][:], dtype=float), 0.0) * 1e6
                   * numpy.ma.filled(numpy.ma.asarray(nc.variables["landfrac"][:], dtype=float), 0.0))
        for name in names:
            var = nc.variables.get(name)
            if var is None:
                missing[name] = "it is not in its h0a files"
                continue
            if var.dimensions != ("time", "lndgrid"):
                missing[name] = f"it is on ({', '.join(var.dimensions)}), not (time, lndgrid)"
                continue
            units = str(getattr(var, "units", "")).strip()
            if units != file_units[name]:
                missing[name] = f"its units are {units or 'none'}, not {file_units[name]} as global_means.yaml says"
                continue
            data = numpy.ma.filled(numpy.ma.masked_invalid(numpy.ma.asarray(var[:], dtype=float)), 0.0)
            per_time = (data.reshape(days.size, -1) * land_m2).sum(axis=1) * lnd_factor(units)
            totals[name] = float((per_time * days).sum())
    return float(days.sum()), totals, missing


def annual_lnd_means(directory, names, kept, warn, file_units):
    """{name: [[year, value], ...]}: each land variable's annual value for each year whose CLM
    h0a files average all of its days, each file weighted by the days it averages. A year in
    kept, {name: {year: value}} from the last run, is not read again. A year with a file that
    can't be read is left out, and so is a variable the files don't have; warn(message) is
    called for each.

    directory: the case's lnd/hist directory.
    file_units: {name: the units CLM writes it in}, its file_units in global_means.yaml."""
    years = {}
    for name in os.listdir(directory):
        if m := LND_FILE.search(name):
            years.setdefault(lnd_file_year(m), []).append(name)
    means = {n: dict(kept.get(n, {})) for n in names}
    absent = {}
    for year, files in sorted(years.items()):
        needed = [n for n in names if year not in means[n] and n not in absent]
        if not needed:
            continue
        days, sums = 0.0, {n: 0.0 for n in needed}
        try:
            for name in files:
                file_days, totals, missing = lnd_file_totals(os.path.join(directory, name), needed, file_units)
                days += file_days
                for n in needed:
                    sums[n] = sums[n] + totals[n] if n in totals and sums[n] is not None else None
                absent.update(missing)
        except (OSError, RuntimeError, KeyError, ValueError, IndexError) as e:
            warn(f"year {year}'s CLM h0a files could not be read: {e}")
            continue
        # A year still being run, or one whose files overlap, is read once it has all its days.
        if abs(days - YEAR_DAYS) > 1e-6:
            continue
        for n, total in sums.items():
            if total is not None and numpy.isfinite(total):
                means[n][year] = float(f"{total / days:.{LND_DIGITS}g}")
    for n, why in sorted(absent.items()):
        warn(f"{n} is left out: {why}")
    return {n: [[y, means[n][y]] for y in sorted(means[n])] for n in names if means[n]}


# Each realm, by its list's name in global_means.yaml.
#   hist:    its history directory in a case's directory
#   read:    read(directory, names, kept, warn) gives {name: [[year, value], ...]}
#   files:   its history files, as a warning names them
#   name:    what a name in its list must match
#   example: a name in its list, for the message when one doesn't match
#   digits:  the significant figures its values are kept to
Realm = collections.namedtuple("Realm", "hist read files name example digits")
REALMS = {
    "atm": Realm("atm/hist", annual_atm_means, "its monthly CAM history files", ATM_NAME,
                 '"- name: TREFHT", "- name: FSNT-FLNT" or "- name: ICEFRAC@Mar"', ATM_DIGITS),
    "lnd": Realm("lnd/hist", annual_lnd_means, "its CLM h0a history files", re.compile(r"\w+"),
                 '"- name: TOTSOMC"', LND_DIGITS),
    "ocn": Realm("ocn/hist", annual_ocn_means, "its yearly BLOM history files", re.compile(r"\w+"),
                 '"- name: tempga"', OCN_DIGITS),
    "glc": Realm("glc/hist", annual_glc_means, "its yearly CISM history files", re.compile(r"\w+"),
                 '"- name: total_smb_flux_tavg"', GLC_DIGITS),
}

# The significant figures of values saved before each realm's were recorded.
EARLIER_DIGITS = 6


def digits():
    """{realm: significant figures}: what each realm's values are kept to, recorded next to
    them so that values kept to fewer figures are read again."""
    return {name: realm.digits for name, realm in REALMS.items()}


def drop_imprecise(by_name, variables, saved_digits):
    """by_name, {name: values}, without the variables whose realm now keeps more significant
    figures than saved_digits, {realm: figures}, says they were saved with, so that they are
    read again. A realm missing from saved_digits was saved with EARLIER_DIGITS.

    variables: [{name, realm}], saved with by_name; a name not in it, or with no realm, is an
    atmosphere one."""
    realm_of = {v["name"]: v.get("realm", "atm") for v in variables}
    keep = {}
    for n, values in by_name.items():
        realm = realm_of.get(n, "atm")
        if realm not in REALMS or REALMS[realm].digits <= saved_digits.get(realm, EARLIER_DIGITS):
            keep[n] = values
    return keep


def read_variables(path=VARIABLES_FILE):
    """[{name, label, units, realm}]: the variables listed in global_means.yaml, in the order of
    REALMS, each with the realm whose list it is in. A land variable also has fileUnits, the
    units CLM writes it in, and formula, how its total is computed, as the page shows it.
    Raises ValueError if the file can't be read, a variable has no name, two have the same
    name, or a land variable's file_units are not in LND_UNITS or don't give its units."""
    try:
        with open(path, encoding="utf-8") as f:
            listed = yaml.safe_load(f) or {}
        lists = {realm: listed.get(realm) or [] for realm in REALMS}
    except (OSError, yaml.YAMLError, AttributeError) as e:
        raise ValueError(f"{path} could not be read: {e}") from e
    variables = []
    for realm, entries in lists.items():
        for v in entries:
            if not isinstance(v, dict) or not REALMS[realm].name.fullmatch(str(v.get("name", ""))):
                raise ValueError(f"{path}: each variable in its {realm} list needs a name, as in "
                                 f"{REALMS[realm].example}: {v!r}")
            variable = {"name": str(v["name"]), "label": str(v.get("label") or v["name"]),
                        "units": str(v.get("units") or ""), "realm": realm}
            if realm == "lnd":
                file_units = str(v.get("file_units") or "")
                if file_units not in LND_UNITS:
                    raise ValueError(f"{path}: {v['name']} in its lnd list needs file_units, the units CLM "
                                     f"writes it in, one of {', '.join(LND_UNITS)}: {file_units or 'none'}")
                if variable["units"] != lnd_units(file_units):
                    raise ValueError(f"{path}: {v['name']} in its lnd list is given in {lnd_units(file_units)}, "
                                     f"by its file_units, not {variable['units'] or 'no units'}")
                variable.update(fileUnits=file_units, formula=lnd_formula(variable["name"], file_units))
            variables.append(variable)
    names = [v["name"] for v in variables]
    if len(set(names)) != len(names):
        raise ValueError(f"{path}: a name is listed twice: "
                         + ", ".join(sorted({n for n in names if names.count(n) > 1})))
    return variables


def case_means(case_dir, variables, kept, warn):
    """{name: [[year, value], ...]}: a case's values of the variables, in their order, from its
    history files. A year in kept, {name: {year: value}} from the last run, is not read again.
    A realm whose history directory the case doesn't have, such as the ocean for an
    atmosphere-only case, or whose files can't be listed, keeps the years in kept;
    warn(message) is called for files that can't be read.

    case_dir: the case's directory, holding atm/hist, lnd/hist, ocn/hist and glc/hist.
    variables: [{name, realm}], from read_variables(); a variable with no realm is an
    atmosphere one."""
    names = [v["name"] for v in variables]
    means = series(kept, names)
    for realm_name, realm in REALMS.items():
        realm_names = [v["name"] for v in variables if v.get("realm", "atm") == realm_name]
        hist = os.path.join(case_dir, realm.hist)
        if not realm_names or not os.path.isdir(hist):
            continue
        try:
            if realm_name == "lnd":
                file_units = {v["name"]: v.get("fileUnits") for v in variables if v.get("realm") == "lnd"}
                read_now = realm.read(hist, realm_names, kept, warn, file_units)
            else:
                read_now = realm.read(hist, realm_names, kept, warn)
        except OSError as e:
            warn(f"{realm.files} could not be read, so it is left out: {e}")
            continue
        for n in realm_names:
            means.pop(n, None)
        means.update(read_now)
    return {n: means[n] for n in names if n in means}
