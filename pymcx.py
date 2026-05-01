import logging
import os
import sys
import cProfile
from pathlib import Path

from mc.CrashReport import CrashReport
from mc.server.ServerSettings import ServerSettings
from utils import logger
from utils.OptionParser import PathConverter, OptionParser
from utils.decorators import not_implemented

@not_implemented
def main():
    profile = cProfile.Profile()
    optionParser = OptionParser()

    optionNoGUI = optionParser.accepts("nogui", "nogui").withoutArgChar()
    optionSettingsInit = optionParser.accepts("initSettings", "i").describedAs(
        "Initializes 'server.properties' and 'eula.txt', then quits"
    )
    optionDemoMode = optionParser.accepts("demo")
    optionBonusChest = optionParser.accepts("bonusChest")
    optionForceUpgrade = optionParser.accepts("forceUpgrade")
    optionEraseCache = optionParser.accepts("eraseCache")
    optionRecreateRegionFiles = optionParser.accepts("recreateRegionFiles")
    optionSafeMode = optionParser.accepts("safeMode").describedAs("Loads level with vanilla datapack only")
    optionHelp = optionParser.accepts("help", "h", "help").forHelp().withoutArgChar()
    optionUniverse = optionParser.accepts("universe").withRequiredArg().describedAs("Universe directory").defaultsTo(
        ".", ""
    )
    optionWorld = optionParser.accepts("world").withRequiredArg()
    optionPort = optionParser.accepts("port").withRequiredArg().ofType(int).defaultsTo(-1, 0)
    optionServerId = optionParser.accepts("serverId").withRequiredArg()
    optionJFRProfile = optionParser.accepts("jfrProfile").describedAs(
        "pymcx is not running on Java, so this option is as same as 'cProfile'.")
    optionCProfile = optionParser.accepts("cProfile").describedAs(
        "Enables cProfile profiling. The output file will be 'pymcx_profile.prof' in the current directory.")
    optionPIDFile = optionParser.accepts("pidFile").withRequiredArg().withValuesConvertedBy(PathConverter())
    optionNonOptions = optionParser.nonOptions()

    try:
        options = optionParser.parse()
        if options.has(optionHelp):
            optionParser.printHelp(sys.stderr)
            return

        pid_file_path = options.valueOf(optionPIDFile)
        if pid_file_path is not None:
            write_pid_file(pid_file_path)

        CrashReport.init_crash_report()
        if options.has(optionJFRProfile):
            logging.warning("JFR profiling is not supported in Python. Enabling cProfile instead.")
            profile.enable()
        elif options.has(optionCProfile):
            profile.enable()

        logger.info('Starting Minecraft server...')
        # boot

        settingsFile = Path("server.properties")
        eulaFile = Path("eula.txt")

        settings = ServerSettings(settingsFile)
        settings.force_save()

        # RegionFileVersion.configure(settings.getProperties().regionFileComression);

        if options.has(optionSettingsInit):
            logger.info("Initialized '{}' and '{}'", settingsFile.absolute(), eulaFile.absolute())
            return


    except Exception as e:
        logging.critical('Failed to start server: ', exc_info=e)



def write_pid_file(path: Path) -> None:
    try:
        pid = os.getpid()
        path.write_text(str(pid))
    except IOError as e:
        raise RuntimeError(f"Failed to write PID file: {e}") from e

def save_profile(profile: cProfile.Profile, filename: str = "pymcx_profile.prof") -> None:
    try:
        profile.dump_stats(filename)
        logging.info(f"Profile saved to {filename}")
    except IOError as e:
        logging.error(f"Failed to save profile: {e}", exc_info=e)

if __name__ == "__main__":
    main()
