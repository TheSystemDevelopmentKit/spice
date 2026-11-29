"""
=======
VACASK
=======

Simulator specific definitions for VACASK.

Initially written by Miikka Mäki, 2026
"""

import os
import re
from spice.spice_common import spice_common
import numpy as np
import traceback
import pandas as pd
import subprocess
import multiprocessing
import glob
from pathlib import Path

from spice.vacask.vacask_rawread import rawread


class vacask(spice_common):
    """This class is used as instance in simulatormodule property of
    spice class. Contains language dependent definitions.

    Parameters
    ----------
    parent: object, None (mandatory to define). TheSyDeKick parent entity object for this simulator class.

    **kwargs :
       None


    """

    def __init__(self, parent=None, **kwargs):
        if parent is None:
            self.print_log(type="F", msg="Parent of simulator module not given")
        else:
            self.parent = parent

    @property
    def syntaxdict(self):
        """dict : Internally used dictionary for syntax conversions"""
        self.print_log(
            type="O", msg="Syntaxdict is obsoleted. Access properties directly"
        )
        self._syntaxdict = {
            "cmdfile_ext": self.cmdfile_ext,
            "resultfile_ext": self.resultfile_ext,
            "commentchar": self.commentchar,
            "commentline": self.commentline,
            "nprocflag": self.nprocflag,
            "simulatorcmd": self.simulatorcmd,
            "dcsource_declaration": self.dcsource_declaration,
            "parameter": self.parameter,
            "option": self.option,
            "include": self.include,
            "dspfinclude": self.dspfinclude,
            "subckt": self.subckt,
            "lastline": self.lastline,
            "eventoutdelim": self.eventoutdelim,  # Two spaces
            "csvskip": self.csvskip,
        }
        return self._syntaxdict

    @syntaxdict.setter
    def syntaxdict(self, value):
        self._syntaxdict = value

    @property
    def cmdfile_ext(self):
        """str : Extension of the command file"""
        return ".inc"

    @property
    def resultfile_ext(self):
        """str : Extension of the result file"""
        return ".raw"

    @property
    def commentchar(self):
        """str : Comment character of the simulator"""
        return "//"

    @property
    def commentline(self):
        """str : Comment line for the simulator"""
        return "/*************************/\n"

    @property
    def nprocflag(self):
        """str : String for defining multithread execution"""
        # return "openblas_set_num_threads"  # TODO: not sure
        return "-n"

    @property
    def simulatorcmd(self):
        """str : Simulator execution command
        (Default: 'vacask')
        """
        return "vacask"

    @property
    def dcsource_declaration(self):
        """str : DC source declaration"""
        self.print_log(
            type="F", msg="DC source declaration not defined for ngspice"
        )
        return ""  # v{name} ({p} {m}) v dc=

    @property
    def parameter(self):
        """str : Netlist parameter definition string"""
        return ""  # don't know

    @property
    def option(self):
        """str : Netlist option definition string"""
        return "options"

    @property
    def include(self):
        """str : Netlist include string"""
        return "include"

    @property
    def dspfinclude(self):
        """str : Netlist dspf-file include string"""
        return "include"

    @property
    def subckt(self):
        """str : Subcircuit include string"""
        return "subckt"

    @property
    def lastline(self):
        """str : Last line of the simulator command file"""
        return "endc"

    @property
    def eventoutdelim(self):
        """str : Delimiter for the events"""
        return "  "  # Two spaces TODO: what is this even?

    @property
    def csvskip(self):
        """Needs documentation. Lines skipped in result file : int"""
        return 1  # TODO

    @property
    def plflag_simcmd_prefix(self):
        """
        Simulator specific prefix for enabling postlayout optimization
        Postfix comes from self.plflag (user defined)
        """
        if not hasattr(self, "_plflag_simcmd_prefix"):
            self.print_log(
                type="I",
                msg="Postlayout prefix unsupported for %s"
                % (self.parent.model),
            )
            self._plflag_simcmd_prefix = ""
        return self._plflag_simcmd_prefix

    @property
    def plflag(self):
        """
        Postlayout simulation accuracy/RC reduction flag.
        """
        self.print_log(
            type="W",
            msg="Postlayout flag unsupported for %s" % (self.parent.model),
        )
        if not hasattr(self, "_plflag"):
            self._plflag = ""
        return self._plflag

    @plflag.setter
    def plflag(self, val):
        self.print_log(type="W", msg="Postlayout flag unsupported for vacask")

    @property
    def plotprogram(self):
        """str : Sets the program to be used for visualizing waveform databases.
        Default 'gnuplot'.
        """
        if not hasattr(self, "_plotprogram"):
            self._plotprogram = "gnuplot"
        return self._plotprogram

    @plotprogram.setter
    def plotprogram(self, value):
        if value not in ["gnuplot"]:
            self.print_log(
                type="F",
                msg="%s not supported for plotprogram, only gnuplot is  supported",
            )
        else:
            self._plotprogram = value

    @property
    def plotprogcmd(self):
        """str : Command to be run for interactive simulations."""
        if not hasattr(self, "_plotprogcmd"):
            if self.plotprogram == "ezwave":
                self._plotprogcmd = "%s -MAXWND -LOGfile %s/ezwave.log %s &" % (
                    self.plotprogram,
                    self.parent.spicesimpath,
                    self.parent.spicedbpath,
                )
            elif self.plotprogram == "viva":
                self._plotprogcmd = "%s -datadir %s -nocdsinit &" % (
                    self.plotprogram,
                    self.parent.spicedbpath,
                )
            else:
                self.print_log(
                    type="F",
                    msg="Unsupported plot program '%s'." % self.plotprogram,
                )
        return self._plotprogcmd

    @plotprogcmd.setter
    def plotprogcmd(self, value):
        self._plotprogcmd = value

    @property
    def spicecmd(self):
        """str : Simulation command string to be executed on the command line.
        Automatically generated.
        """
        if not hasattr(self, "_vacask_spicecmd"):
            if self.parent.nproc:
                nprocflag = " %s %d " % (self.nprocflag, self.parent.nproc)
                self.print_log(
                    type="I", msg="Enabling multithreading '%s'." % nprocflag
                )
            else:
                nprocflag = ""

            if self.parent.postlayout:
                self.print_log(
                    type="W",
                    msg="Post-layout optimization not suported for VACASK",
                )

            if self.parent.interactive_spice:
                self.print_log(
                    type="W",
                    msg="Interactive spice not available for VACASK",
                )
            try:
                tomlfile = self.GLOBALS["VACASKTOMLFILE"]
            except:
                self.print_log(
                    type="F",
                    msg="VACASKTOMLFILE not found for VACASK!",
                )

            self._vacask_spicecmd = (
                self.parent.spice_submission
                + self.simulatorcmd
                + nprocflag
                + " --tomlfile "
                + tomlfile
                + " -o "
                + self.parent.spicesimpath
                + " "
                + self.parent.spicetbsrc
            )
        return self._vacask_spicecmd

    def run_plotprogram(self):
        """Starting a parallel process for waveform viewer program.

        The plotting program command can be set with 'plotprogram'.
        """
        self.print_log(
            type="W", msg="Interactive plotting not implemented for vacask."
        )
        return 0

    def read_sp_result(self, **kwargs):
        """Internally called function to read the S-parameter simulation results"""
        read_type = kwargs.get("read_type")
        try:
            if "sp" in self.parent.simcmd_bundle.Members.keys():
                self.extracts.Members.update({read_type: {}})
                sweep = False
                # For distributed runs
                if self.parent.distributed_run:
                    # TODO: check functionality and implement
                    self.print_log(
                        type="E",
                        msg=f"Distributed runs not currently supported for \
                                    S-parameter analyses.",
                    )
                else:
                    path = os.path.join(
                        self.parent.spicesimpath,
                        "tb_%s.raw" % self.parent.name,
                    )
                # Sort files such that the sweeps are in correct order.
                if sweep:
                    # TODO: sweeping in VACASK
                    self.print_log(
                        type="E",
                        msg="S-parameter analysis sweep has not yet been implemented!",
                    )
                else:
                    files = glob.glob(path)
                    if len(files) > 1:  # This should not happen
                        self.print_log(
                            type="W",
                            msg="S-parameter analysis was not a sweep, but for \
                                        some reason multiple output files were found. \
                                        results may be in wrong order!",
                        )
                    # Read the raw file
                    file = os.path.join(
                        self.parent.spicesimpath,
                        "%s.raw" % self.parent.runname,
                    )
                    raw = rawread(file)
                    if len(raw.arrs) == 0:
                        self.print_log(
                            type="E", msg="No data found in raw file %s" % file
                        )
                        return

                    result = {}
                    # Get the first plot's data and metadata
                    varnames = raw.arrs[0][0]["varnames"]
                    f_idx = varnames.index("frequency")
                    frequency = raw.arrs[0][1][f_idx]
                    strip_tbl = str.maketrans("", "", "(),")
                    for idx, sp in enumerate(varnames):
                        if sp != "frequency":
                            name = sp.translate(strip_tbl)
                            data = raw.arrs[0][1][idx]
                            result[name] = np.vstack((frequency, data)).T

                    rd = {
                        0: {"param": "nosweep", "value": 0, read_type: result}
                    }
                self.extracts.Members[read_type].update({"results": rd})
        except:
            self.print_log(type="W", msg=traceback.format_exc())
            self.print_log(
                type="W",
                msg="Something went wrong while extracting S-parameters",
            )

    def read_noise_result(self, **kwargs):
        """Internally called function to read the noise simulation results"""
        try:
            if "noise" in self.parent.simcmd_bundle.Members.keys():
                self.extracts.Members.update({"noise": {}})
                base = re.compile(
                    rf"^{re.escape(self.parent.runname)}(\d+)\.raw$"
                )
                files = []
                dirpath = Path(self.parent.spicesimpath)
                if (dirpath / f"{self.parent.runname}.raw").exists():
                    files.append((None, str(base)))
                # Read the raw file
                raw = rawread(file)
                if len(raw.arrs) == 0:
                    self.print_log(
                        type="E", msg="No data found in raw file %s" % file
                    )
                    return

                onoise = []
                inoise = []
                freq = []
                # # Get the first plot's data and metadata
                # data = raw.arrs[0][1][0]
                # varnames = raw.arrs[0][0]["varnames"]

                if len(files) > 0:
                    with open(files[0], "r") as f:
                        for line in f:
                            values = line.split()
                            freq.append(float(values[0]))
                            onoise.append(float(values[1]))
                            inoise.append(float(values[3]))
                self.extracts.Members["noise"].update(
                    {"onoise_spectrum": onoise}
                )
                self.extracts.Members["noise"].update(
                    {"inoise_spectrum": inoise}
                )
                self.extracts.Members["noise"].update({"freq": freq})
                self.extracts.Members.update({"oppts": {}})
        except:
            self.print_log(type="W", msg=traceback.format_exc())
            self.print_log(
                type="W",
                msg="Something went wrong while extracting results of noise simulation.",
            )
        return None, None

    def read_stb_result(self, **kwargs):
        """Internally called function to read the stb simulation results"""
        self.print_log(
            type="W",
            msg="Reading stb results not yet implemented.",
        )

    def create_nested_sweepresult_dict(
        self, level, fileptr, sweeps_ran_dict, files, read_type
    ):
        """Documentation missing"""
        self.print_log(
            type="F",
            msg="create_nested_sweepresulsts unsupported for %s"
            % (self.parent.model),
        )
        return None, None

    def read_oppts(self):
        """Internally called function to read the DC operating points of the circuit"""
        try:
            if "dc" in self.parent.simcmd_bundle.Members.keys():
                self.extracts.Members.update({"oppts": {}})
                # TODO: SWEEP AND MC
                file = os.path.join(
                    self.parent.spicesimpath,
                    "%s.raw" % self.parent.runname,
                )
                # Read the raw file
                raw = rawread(file)
                if len(raw.arrs) == 0:
                    self.print_log(
                        type="E", msg="No data found in raw file %s" % file
                    )
                    return

                # Get the first plot's data and metadata
                data = raw.arrs[0][1][0]
                varnames = raw.arrs[0][0]["varnames"]

                for i in range(len(varnames)):
                    dev = ".".join(
                        varnames[i].replace(".", ":").split(":")[0:-1]
                    )
                    param = varnames[i].replace(".", ":").split(":")[-1]
                    val = data[i]
                    if dev not in self.extracts.Members["oppts"]:
                        self.extracts.Members["oppts"].update({dev: {}})
                    # Found new parameter for device
                    if param not in self.extracts.Members["oppts"][dev]:
                        self.extracts.Members["oppts"][dev].update(
                            {param: [val]}
                        )
                    else:  # Parameter already existed, just append value. This can occur in e.g. sweeps
                        self.extracts.Members["oppts"][dev][param].append(val)
            else:  # DC analysis not in simcmds, oppts is empty
                self.extracts.Members.update({"oppts": {}})

        except:
            self.print_log(type="W", msg=traceback.format_exc())
            self.print_log(
                type="W",
                msg="Something went wrong while extracting DC operating points.",
            )

    def parse_io_from_file(self, filepath, start, stop, dtype, labels, queue):
        """Parse specific lines from a vacask print file.

        This is wrapped to a function to allow parallelism.
        """
        self.print_log(type="W", msg="IO file parse not impemented yet")

    def read_output_file(self, file, dtype):
        """
        Interfacing function to read in results from an output file.
        Reads VACASK .raw files and populates iofile_eventdict with the data.
        """
        try:
            # Ensure file is synced to disk
            os.system("sync %s" % self.parent.spicesimpath)

            # Read the raw file
            raw = rawread(file)

            if len(raw.arrs) == 0:
                self.print_log(
                    type="E", msg="No data found in raw file %s" % file
                )
                return

            # Get the first plot's data and metadata
            data = raw.arrs[0][1]  # shape: (npoints, nvars)
            varnames = raw.arrs[0][0]["varnames"]
            flags = raw.arrs[0][0]["flags"]

            # Check if data is complex
            is_complex_data = b"complex" in flags

            # Regex to extract labels from variable names like v(out) -> out
            label_match = re.compile(r"\(([^)]+)\)")

            # The first column is typically the independent variable (time or frequency)
            x_data = data[:, 0]
            if np.iscomplexobj(x_data):
                x_data = x_data.real

            # Iterate through all variables and match them to iofile_eventdict keys
            for col_idx, varname in enumerate(varnames):
                # Skip the independent variable (first column)
                if col_idx == 0:
                    continue

                # Extract label from varname
                labelgrp = label_match.findall(varname)
                if labelgrp:
                    label = labelgrp[0].upper()
                else:
                    label = varname.upper()

                # Check if this label exists in iofile_eventdict
                if label in self.parent.iofile_eventdict:
                    signal_data = data[:, col_idx]

                    # Handle complex data
                    if dtype == "complex":
                        if is_complex_data:
                            temp = np.vstack((x_data, signal_data)).T
                        else:
                            temp = np.vstack((x_data, signal_data + 0j)).T
                    else:
                        if is_complex_data:
                            temp = np.vstack((x_data, signal_data.real)).T
                        else:
                            temp = np.vstack((x_data, signal_data.real)).T

                    self.parent.iofile_eventdict[label] = temp

            # Check for unmatched labels
            unmatched = [
                k
                for k in self.parent.iofile_eventdict.keys()
                if self.parent.iofile_eventdict[k] is None
            ]
            if unmatched:
                self.print_log(
                    type="W",
                    msg="Could not match raw file variables to these output labels: %s"
                    % unmatched,
                )

        except Exception as e:
            self.print_log(
                type="E", msg="Error reading output file: %s" % str(e)
            )
            self.print_log(type="E", msg=traceback.format_exc())
