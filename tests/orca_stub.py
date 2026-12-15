"""Minimal stand-in for OrcaSlicer's built-in `orca` module, shaped after the 2.5.0 bindings."""
import enum
import json
import sys
import types

orca = types.ModuleType("orca")
slicing = types.ModuleType("orca.slicing")


class Step(enum.Enum):
    posSlice = 0
    posPerimeters = 1
    posInfill = 2
    psSkirtBrim = 3
    psGCodePostProcess = 4


class PluginResult(enum.Enum):
    Success = 0
    Skipped = 1
    RecoverableError = 2
    FatalError = 3


class ExecutionResult:
    def __init__(self, status, message="", data=""):
        self.status, self.message, self.data = status, message, data

    @staticmethod
    def success(message="", data=""):
        return ExecutionResult(PluginResult.Success, message, data)

    @staticmethod
    def skipped(message=""):
        return ExecutionResult(PluginResult.Skipped, message)

    @staticmethod
    def failure(status, message, data=""):
        return ExecutionResult(status, message, data)

    def __repr__(self):
        return "<%s %r>" % (self.status.name, self.message)


class SlicingPipelineCapabilityBase:
    _saved_config = None            # tests set this to a dict to emulate a saved config

    def get_default_config(self):
        return {}

    def get_config(self):
        return json.dumps(self._saved_config if self._saved_config is not None else self.get_default_config())


class Base:
    pass


registered = []
packages = []


def plugin(cls):
    packages.append(cls)
    return cls


def register_capability(cls):
    registered.append(cls)


class Ctx:
    def __init__(self, gcode_path="", step=Step.psGCodePostProcess, host="File", output_name="out.gcode"):
        self.gcode_path, self.step, self.host, self.output_name = gcode_path, step, host, output_name
        self.print = None
        self.object = None
        self.orca_version = "2.5.0"

    def config_value(self, key):
        return None

    def cancelled(self):
        return False


slicing.Step = Step
slicing.SlicingPipelineCapabilityBase = SlicingPipelineCapabilityBase
slicing.SlicingPipelineContext = Ctx
orca.slicing = slicing
orca.ExecutionResult = ExecutionResult
orca.PluginResult = PluginResult
orca.plugin = plugin
orca.base = Base
orca.register_capability = register_capability
sys.modules["orca"] = orca
sys.modules["orca.slicing"] = slicing


def load_plugin(path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("neptune_overlay_plugin", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert len(packages) == 1, "exactly one @orca.plugin class expected"
    packages[0]().register_capabilities()
    return mod
