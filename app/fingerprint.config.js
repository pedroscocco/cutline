// What counts as "native code" for over-the-air updates (ADR 0011). Expo's balanced
// preset, plus: package.json scripts and .gitignore never reach the APK.
/** @type {import('@expo/fingerprint').Config} */
module.exports = {
  sourceSkips: [
    'PackageJsonAndroidAndIosScriptsIfNotContainRun', 'ExpoConfigVersions', 'ExpoConfigRuntimeVersionIfString',
    'EasJson', 'Easignore', 'AutolinkingConfigPaths', 'PackageJsonScriptsAll', 'GitIgnore',
  ],
};
