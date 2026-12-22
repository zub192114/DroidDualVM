from pathlib import Path
import stat
H = chr(35)
def write_file(rel_path, content, executable=False): target = Path(rel_path); target.parent.mkdir(parents=True, exist_ok=True); cleaned = content.lstrip("\n"); target.write_text(cleaned, encoding="utf-8", newline="\n"); executable and target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH); print(f"[OK] Generated {rel_path} ({len(cleaned.encode('utf-8'))} bytes)")

write_file("settings.gradle.kts", r"""
pluginManagement {
repositories {
google()
mavenCentral()
gradlePluginPortal()
}
}

dependencyResolutionManagement {
repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
repositories {
google()
mavenCentral()
}
}

rootProject.name = "DroidDualVM"
include(":app")
""")

write_file("build.gradle.kts", r"""
plugins {
id("com.android.application") version "8.7.3" apply false
id("org.jetbrains.kotlin.android") version "2.0.21" apply false
id("org.jetbrains.kotlin.plugin.compose") version "2.0.21" apply false
}
""")

write_file("gradle.properties", r"""
org.gradle.jvmargs=-Xmx2048m -Dfile.encoding=UTF-8
android.useAndroidX=true
android.nonTransitiveRClass=true
kotlin.code.style=official
""")

write_file("app/proguard-rules.pro", r"""
-keepclasseswithmembernames,includedescriptorclasses class * {
native <methods>;
}
-keep class com.droiddual.vm.core.NativeProbe { *; }
-keep class com.droiddual.vm.profile.DroidDualDeviceAdminReceiver { *; }
""")

write_file("app/build.gradle.kts", r"""
plugins {
id("com.android.application")
id("org.jetbrains.kotlin.android")
id("org.jetbrains.kotlin.plugin.compose")
}

android {
namespace = "com.droiddual.vm"
compileSdk = 35
ndkVersion = "27.0.12077973"

defaultConfig {
applicationId = "com.droiddual.vm"
minSdk = 26
targetSdk = 35
versionCode = 1
versionName = "1.0.0"

testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"

ndk {
abiFilters += listOf("arm64-v8a", "armeabi-v7a", "x86_64")
}

externalNativeBuild {
cmake {
arguments += listOf("-DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON")
}
}

vectorDrawables {
useSupportLibrary = true
}
}

buildTypes {
release {
isMinifyEnabled = true
isShrinkResources = true
proguardFiles(
getDefaultProguardFile("proguard-android-optimize.txt"),
"proguard-rules.pro"
)
}
debug {
isMinifyEnabled = false
}
}

externalNativeBuild {
cmake {
path = file("src/main/cpp/CMakeLists.txt")
version = "3.22.1"
}
}

compileOptions {
sourceCompatibility = JavaVersion.VERSION_17
targetCompatibility = JavaVersion.VERSION_17
}

kotlinOptions {
jvmTarget = "17"
}

buildFeatures {
compose = true
buildConfig = true
}

packaging {
resources {
excludes += "/META-INF/{AL2.0,LGPL2.1}"
}
}

lint {
abortOnError = false
checkReleaseBuilds = false
}
}

dependencies {
implementation("androidx.core:core-ktx:1.15.0")
implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.7")
implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")
implementation("androidx.activity:activity-compose:1.9.3")

implementation(platform("androidx.compose:compose-bom:2024.12.01"))
implementation("androidx.compose.ui:ui")
implementation("androidx.compose.ui:ui-graphics")
implementation("androidx.compose.material3:material3")
implementation("androidx.compose.material:material-icons-extended")

implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")

testImplementation("junit:junit:4.13.2")
}
""")

write_file("app/src/main/cpp/CMakeLists.txt", r"""
cmake_minimum_required(VERSION 3.22.1)
project(droiddual_probe C)

add_library(droiddual_probe SHARED sys_probe.c)
target_compile_options(droiddual_probe PRIVATE -O2 -Wall -Wextra -Wno-unused-parameter)
target_link_options(droiddual_probe PRIVATE "-Wl,-z,max-page-size=16384")
""")

write_file("app/src/main/cpp/sys_probe.c", r"""
#include <errno.h>
#include <fcntl.h>
#include <jni.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/sysinfo.h>
#include <sys/system_properties.h>
#include <sys/utsname.h>
#include <unistd.h>

static jlong parse_meminfo_kb(const char *target_key) {
FILE *fp = fopen("/proc/meminfo", "r");
if (fp == NULL) {
return -1;
}
char line[256];
size_t key_len = strlen(target_key);
jlong result_kb = -1;

while (fgets(line, sizeof(line), fp) != NULL) {
if (strncmp(line, target_key, key_len) == 0) {
char *p = line + key_len;
while (*p == ' ' || *p == '\t') {
p++;
}
unsigned long long value_kb = strtoull(p, NULL, 10);
if (value_kb > 0) {
result_kb = (jlong)value_kb;
}
break;
}
}
fclose(fp);
return result_kb;
}

JNIEXPORT jlong JNICALL
Java_com_droiddual_vm_core_NativeProbe_nativeGetTotalRamBytes(JNIEnv *env, jobject thiz) {
jlong kb = parse_meminfo_kb("MemTotal:");
if (kb > 0) {
return kb * 1024LL;
}
struct sysinfo info;
if (sysinfo(&info) == 0) {
return (jlong)((uint64_t)info.totalram * (uint64_t)info.mem_unit);
}
return 0LL;
}

JNIEXPORT jlong JNICALL
Java_com_droiddual_vm_core_NativeProbe_nativeGetAvailableRamBytes(JNIEnv *env, jobject thiz) {
jlong kb = parse_meminfo_kb("MemAvailable:");
if (kb > 0) {
return kb * 1024LL;
}
struct sysinfo info;
if (sysinfo(&info) == 0) {
return (jlong)((uint64_t)info.freeram * (uint64_t)info.mem_unit);
}
return 0LL;
}

JNIEXPORT jstring JNICALL
Java_com_droiddual_vm_core_NativeProbe_nativeGetKernelRelease(JNIEnv *env, jobject thiz) {
struct utsname u;
if (uname(&u) == 0) {
return (*env)->NewStringUTF(env, u.release);
}
return (*env)->NewStringUTF(env, "unknown");
}

JNIEXPORT jstring JNICALL
Java_com_droiddual_vm_core_NativeProbe_nativeGetSystemProperty(
JNIEnv *env, jobject thiz, jstring jkey) {
if (jkey == NULL) {
return (*env)->NewStringUTF(env, "");
}
const char *key = (*env)->GetStringUTFChars(env, jkey, NULL);
if (key == NULL) {
return (*env)->NewStringUTF(env, "");
}
char value[PROP_VALUE_MAX];
memset(value, 0, sizeof(value));
__system_property_get(key, value);
(*env)->ReleaseStringUTFChars(env, jkey, key);
return (*env)->NewStringUTF(env, value);
}

JNIEXPORT jint JNICALL
Java_com_droiddual_vm_core_NativeProbe_nativeCheckDeviceNode(
JNIEnv *env, jobject thiz, jstring jpath) {
if (jpath == NULL) {
return 0;
}
const char *path = (*env)->GetStringUTFChars(env, jpath, NULL);
if (path == NULL) {
return 0;
}
struct stat st;
int status = 0;
if (stat(path, &st) != 0) {
if (errno == EACCES || errno == EPERM) {
status = 2;
} else {
status = 0;
}
} else {
int fd = open(path, O_RDWR | O_CLOEXEC);
if (fd >= 0) {
close(fd);
status = 1;
} else if (errno == EACCES || errno == EPERM) {
status = 2;
} else {
status = 3;
}
}
(*env)->ReleaseStringUTFChars(env, jpath, path);
return (jint)status;
}

JNIEXPORT jlong JNICALL
Java_com_droiddual_vm_core_NativeProbe_nativeGetPageSize(JNIEnv *env, jobject thiz) {
long ps = sysconf(_SC_PAGESIZE);
return ps > 0 ? (jlong)ps : 4096LL;
}

JNIEXPORT jint JNICALL
Java_com_droiddual_vm_core_NativeProbe_nativeGetCpuCount(JNIEnv *env, jobject thiz) {
long n = sysconf(_SC_NPROCESSORS_CONF);
return n > 0 ? (jint)n : 1;
}

JNIEXPORT jint JNICALL
Java_com_droiddual_vm_core_NativeProbe_nativeGetMaxCpuTempMilliC(JNIEnv *env, jobject thiz) {
int max_temp = -1;
char path[64];
char buf[32];
for (int i = 0; i < 20; i++) {
snprintf(path, sizeof(path), "/sys/class/thermal/thermal_zone%d/temp", i);
FILE *fp = fopen(path, "r");
if (fp == NULL) {
continue;
}
if (fgets(buf, sizeof(buf), fp) != NULL) {
long val = strtol(buf, NULL, 10);
if (val > 1000 && val < 150000 && (int)val > max_temp) {
max_temp = (int)val;
} else if (val > 10 && val < 150) {
int milli = (int)(val * 1000L);
if (milli > max_temp) {
max_temp = milli;
}
}
}
fclose(fp);
}
return (jint)max_temp;
}
""")

write_file("app/src/main/AndroidManifest.xml", r"""
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
xmlns:tools="http://schemas.android.com/tools">

<uses-permission android:name="android.permission.INTERNET" />
<uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
<uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
<uses-permission android:name="android.permission.FOREGROUND_SERVICE_SPECIAL_USE" />
<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
<uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED" />
<uses-permission
android:name="android.permission.QUERY_ALL_PACKAGES"
tools:ignore="QueryAllPackagesPermission" />

<uses-permission
android:name="android.permission.MANAGE_VIRTUAL_MACHINE"
tools:ignore="ProtectedPermissions" />
<uses-permission
android:name="android.permission.USE_CUSTOM_VIRTUAL_MACHINE"
tools:ignore="ProtectedPermissions" />

<application
android:name=".DroidDualApp"
android:allowBackup="false"
android:dataExtractionRules="@xml/data_extraction_rules"
android:fullBackupContent="@xml/backup_rules"
android:icon="@mipmap/ic_launcher"
android:roundIcon="@mipmap/ic_launcher"
android:label="@string/app_name"
android:supportsRtl="true"
android:theme="@style/Theme.DroidDual"
android:usesCleartextTraffic="false">

<activity
android:name=".MainActivity"
android:exported="true"
android:configChanges="orientation|screenSize|screenLayout|keyboardHidden"
android:windowSoftInputMode="adjustResize">
<intent-filter>
<action android:name="android.intent.action.MAIN" />
<category android:name="android.intent.category.LAUNCHER" />
</intent-filter>
</activity>

<service
android:name=".net.VirtualFirewallVpnService"
android:exported="false"
android:permission="android.permission.BIND_VPN_SERVICE"
android:foregroundServiceType="specialUse">
<intent-filter>
<action android:name="android.net.VpnService" />
</intent-filter>
<property
android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE"
android:value="Local sinkhole firewall enforcing virtual Wi-Fi, virtual mobile data, and per-app internet access controls." />
</service>

<service
android:name=".vm.VmRuntimeService"
android:exported="false"
android:foregroundServiceType="specialUse">
<property
android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE"
android:value="Lifecycle supervisor for user-supplied local virtual machine guest runtime processes." />
</service>

<receiver
android:name=".profile.DroidDualDeviceAdminReceiver"
android:exported="true"
android:permission="android.permission.BIND_DEVICE_ADMIN">
<meta-data
android:name="android.app.device_admin"
android:resource="@xml/device_admin_policies" />
<intent-filter>
<action android:name="android.app.action.DEVICE_ADMIN_ENABLED" />
<action android:name="android.app.action.PROFILE_PROVISIONING_COMPLETE" />
</intent-filter>
</receiver>

<receiver
android:name=".receiver.BootReceiver"
android:exported="false">
<intent-filter>
<action android:name="android.intent.action.BOOT_COMPLETED" />
<action android:name="android.intent.action.MY_PACKAGE_REPLACED" />
</intent-filter>
</receiver>

</application>
</manifest>
""")

write_file("app/src/main/res/values/strings.xml", r"""
<resources>
<string name="app_name">DroidDual VM</string>
<string name="vpn_channel_name">Virtual Network Firewall</string>
<string name="vm_channel_name">Virtual Machine Runtime</string>
<string name="admin_description">Creates an isolated Android Work Profile with separate storage, Play Store, and network controls.</string>
</resources>
""")

write_file("app/src/main/res/values/colors.xml", r"""
<resources>
<color name="ic_launcher_bg">#0F172A</color>
</resources>
""")

write_file("app/src/main/res/values/themes.xml", r"""
<resources>
<style name="Theme.DroidDual" parent="android:Theme.Material.NoActionBar" />
</resources>
""")

write_file("app/src/main/res/drawable/ic_launcher_foreground.xml", r"""
<vector xmlns:android="http://schemas.android.com/apk/res/android"
android:width="108dp"
android:height="108dp"
android:viewportWidth="108"
android:viewportHeight="108">
<path
android:fillColor="#38BDF8"
android:pathData="M34,26h28c4.4,0 8,3.6 8,8v40c0,4.4 -3.6,8 -8,8H34c-4.4,0 -8,-3.6 -8,-8V34c0,-4.4 3.6,-8 8,-8zM34,34v36h28V34H34z" />
<path
android:fillColor="#22C55E"
android:pathData="M48,32h26c4.4,0 8,3.6 8,8v36c0,4.4 -3.6,8 -8,8H48c-4.4,0 -8,-3.6 -8,-8V40c0,-4.4 3.6,-8 8,-8zM48,40v32h26V40H48z" />
</vector>
""")

write_file("app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml", r"""
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
<background android:drawable="@color/ic_launcher_bg" />
<foreground android:drawable="@drawable/ic_launcher_foreground" />
</adaptive-icon>
""")

write_file("app/src/main/res/xml/device_admin_policies.xml", r"""
<device-admin xmlns:android="http://schemas.android.com/apk/res/android">
<uses-policies>
<force-lock />
</uses-policies>
</device-admin>
""")

write_file("app/src/main/res/xml/backup_rules.xml", r"""
<full-backup-content>
<exclude domain="sharedpref" path="." />
<exclude domain="file" path="." />
</full-backup-content>
""")

write_file("app/src/main/res/xml/data_extraction_rules.xml", r"""
<data-extraction-rules>
<cloud-backup>
<exclude domain="sharedpref" path="." />
<exclude domain="file" path="." />
</cloud-backup>
<device-transfer>
<exclude domain="sharedpref" path="." />
<exclude domain="file" path="." />
</device-transfer>
</data-extraction-rules>
""")

write_file("app/src/main/kotlin/com/droiddual/vm/DroidDualApp.kt", r"""
package com.droiddual.vm

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.os.Build

class DroidDualApp : Application() {
override fun onCreate() {
super.onCreate()
createNotificationChannels()
}

private fun createNotificationChannels() {
if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
val nm = getSystemService(NotificationManager::class.java) ?: return
val vpnChannel = NotificationChannel(
CHANNEL_VPN,
getString(R.string.vpn_channel_name),
NotificationManager.IMPORTANCE_LOW
).apply {
description = "Active virtual firewall enforcing network toggles and per-app rules."
setShowBadge(false)
}
val vmChannel = NotificationChannel(
CHANNEL_VM,
getString(R.string.vm_channel_name),
NotificationManager.IMPORTANCE_LOW
).apply {
description = "Active local virtual machine runtime supervisor."
setShowBadge(false)
}
nm.createNotificationChannel(vpnChannel)
nm.createNotificationChannel(vmChannel)
}
}

companion object {
const val CHANNEL_VPN = "droiddual_vpn_channel"
const val CHANNEL_VM = "droiddual_vm_channel"
}
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/core/NativeProbe.kt", r"""
package com.droiddual.vm.core

object NativeProbe {
val isLoaded: Boolean

init {
isLoaded = try {
System.loadLibrary("droiddual_probe")
true
} catch (_: UnsatisfiedLinkError) {
false
}
}

private external fun nativeGetTotalRamBytes(): Long
private external fun nativeGetAvailableRamBytes(): Long
private external fun nativeGetKernelRelease(): String
private external fun nativeGetSystemProperty(key: String): String
private external fun nativeCheckDeviceNode(path: String): Int
private external fun nativeGetPageSize(): Long
private external fun nativeGetCpuCount(): Int
private external fun nativeGetMaxCpuTempMilliC(): Int

fun getTotalRamBytes(): Long = if (isLoaded) nativeGetTotalRamBytes() else 0L
fun getAvailableRamBytes(): Long = if (isLoaded) nativeGetAvailableRamBytes() else 0L
fun getKernelRelease(): String = if (isLoaded) nativeGetKernelRelease() else System.getProperty("os.version").orEmpty()
fun getSystemProperty(key: String): String = if (isLoaded) nativeGetSystemProperty(key) else ""
fun checkDeviceNode(path: String): Int = if (isLoaded) nativeCheckDeviceNode(path) else 0
fun getPageSize(): Long = if (isLoaded) nativeGetPageSize() else 4096L
fun getCpuCount(): Int = if (isLoaded) nativeGetCpuCount() else Runtime.getRuntime().availableProcessors().coerceAtLeast(1)
fun getMaxCpuTempMilliC(): Int = if (isLoaded) nativeGetMaxCpuTempMilliC() else -1
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/core/CapabilityModels.kt", r"""
package com.droiddual.vm.core

enum class DeviceTier(val label: String) {
LOW("Lightweight (Low-RAM)"),
BALANCED("Balanced (Mid-Range)"),
PERFORMANCE("Performance (High-End)")
}

enum class DeviceNodeState(val label: String) {
ABSENT("Not present"),
ACCESSIBLE("Accessible (R/W)"),
DENIED("Present, permission/SELinux denied"),
ERROR("Present, unavailable");

companion object {
fun fromCode(code: Int): DeviceNodeState = when (code) {
1 -> ACCESSIBLE
2 -> DENIED
3 -> ERROR
else -> ABSENT
}
}
}

data class ResourceAllocation(
val tier: DeviceTier,
val safeMaxVcpus: Int,
val recommendedVcpus: Int,
val safeMaxRamMb: Int,
val recommendedRamMb: Int,
val recommendedResolution: String
)

data class DeviceCapabilities(
val manufacturer: String,
val model: String,
val androidVersion: String,
val apiLevel: Int,
val primaryAbi: String,
val supportedAbis: List<String>,
val isArm64: Boolean,
val cpuCores: Int,
val totalRamMb: Int,
val availableRamMb: Int,
val internalFreeMb: Long,
val internalTotalMb: Long,
val pageSizeBytes: Long,
val kernelRelease: String,
val kvmState: DeviceNodeState,
val gzvmState: DeviceNodeState,
val hypervisorVersion: String,
val hypervisorVmSupported: String,
val hasAvfApex: Boolean,
val hasManageVmPermission: Boolean,
val hasCustomVmPermission: Boolean,
val supportsManagedProfiles: Boolean,
val isRunningInManagedProfile: Boolean,
val isProfileOwner: Boolean,
val canProvisionManagedProfile: Boolean,
val allocation: ResourceAllocation,
val recommendedEngine: String,
val feasibilityNotes: List<String>
)

object ResourceAllocator {
fun compute(totalRamMb: Int, cpuCores: Int): ResourceAllocation {
val safeCores = cpuCores.coerceAtLeast(1)
val safeMaxVcpus = if (safeCores <= 2) 1 else (safeCores - 2).coerceIn(1, 6)
val safeMaxRamMb = ((totalRamMb * 0.40).toInt() / 128 * 128).coerceIn(256, 6144)

return when {
totalRamMb < 4200 || safeCores <= 4 -> ResourceAllocation(
tier = DeviceTier.LOW,
safeMaxVcpus = safeMaxVcpus.coerceAtMost(2),
recommendedVcpus = 1,
safeMaxRamMb = safeMaxRamMb.coerceAtMost(1024),
recommendedRamMb = safeMaxRamMb.coerceIn(256, 768),
recommendedResolution = "720x1280"
)
totalRamMb < 7800 -> ResourceAllocation(
tier = DeviceTier.BALANCED,
safeMaxVcpus = safeMaxVcpus.coerceAtMost(4),
recommendedVcpus = safeMaxVcpus.coerceIn(2, 3),
safeMaxRamMb = safeMaxRamMb.coerceAtMost(2048),
recommendedRamMb = safeMaxRamMb.coerceIn(1024, 1536),
recommendedResolution = "720x1600"
)
else -> ResourceAllocation(
tier = DeviceTier.PERFORMANCE,
safeMaxVcpus = safeMaxVcpus,
recommendedVcpus = safeMaxVcpus.coerceIn(2, 4),
safeMaxRamMb = safeMaxRamMb,
recommendedRamMb = safeMaxRamMb.coerceIn(2048, 3072),
recommendedResolution = "1080x2400"
)
}
}
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/core/CapabilityDetector.kt", r"""
package com.droiddual.vm.core

import android.app.ActivityManager
import android.app.admin.DevicePolicyManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.Environment
import android.os.StatFs
import android.os.UserManager

object CapabilityDetector {
fun detect(context: Context): DeviceCapabilities {
val pm = context.packageManager
val dpm = context.getSystemService(DevicePolicyManager::class.java)
val um = context.getSystemService(UserManager::class.java)
val am = context.getSystemService(ActivityManager::class.java)

val memInfo = ActivityManager.MemoryInfo()
am?.getMemoryInfo(memInfo)

val nativeTotal = NativeProbe.getTotalRamBytes()
val nativeAvail = NativeProbe.getAvailableRamBytes()
val totalRamBytes = if (nativeTotal > 0L) nativeTotal else memInfo.totalMem
val availRamBytes = if (nativeAvail > 0L) nativeAvail else memInfo.availMem

val totalRamMb = (totalRamBytes / (1024L * 1024L)).toInt().coerceAtLeast(512)
val availRamMb = (availRamBytes / (1024L * 1024L)).toInt().coerceAtLeast(0)

val stat = StatFs(Environment.getDataDirectory().path)
val freeMb = (stat.availableBytes / (1024L * 1024L)).coerceAtLeast(0L)
val totalStorageMb = (stat.totalBytes / (1024L * 1024L)).coerceAtLeast(0L)

val cpuCores = NativeProbe.getCpuCount().coerceAtLeast(1)
val supportedAbis = Build.SUPPORTED_ABIS.toList()
val primaryAbi = supportedAbis.firstOrNull().orEmpty()
val isArm64 = supportedAbis.contains("arm64-v8a")

val kvmState = DeviceNodeState.fromCode(NativeProbe.checkDeviceNode("/dev/kvm"))
val gzvmState = DeviceNodeState.fromCode(NativeProbe.checkDeviceNode("/dev/gzvm"))
val hvVersion = NativeProbe.getSystemProperty("ro.boot.hypervisor.version")
val hvVmSupported = NativeProbe.getSystemProperty("ro.boot.hypervisor.vm.supported")

val hasAvfApex = isPackageInstalled(pm, "com.android.virt")
val hasManageVm = pm.checkPermission(
"android.permission.MANAGE_VIRTUAL_MACHINE",
context.packageName
) == PackageManager.PERMISSION_GRANTED
val hasCustomVm = pm.checkPermission(
"android.permission.USE_CUSTOM_VIRTUAL_MACHINE",
context.packageName
) == PackageManager.PERMISSION_GRANTED

val supportsManagedProfiles = pm.hasSystemFeature(PackageManager.FEATURE_MANAGED_USERS)
val isProfileOwner = dpm?.isProfileOwnerApp(context.packageName) ?: false
val isManagedProfile = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
runCatching { um?.isManagedProfile ?: false }.getOrDefault(isProfileOwner)
} else {
isProfileOwner
}
val canProvision = if (supportsManagedProfiles && !isManagedProfile) {
runCatching {
dpm?.isProvisioningAllowed(DevicePolicyManager.ACTION_PROVISION_MANAGED_PROFILE) ?: false
}.getOrDefault(false)
} else {
false
}

val allocation = ResourceAllocator.compute(totalRamMb, cpuCores)
val notes = mutableListOf<String>()

val recommendedEngine = when {
isManagedProfile -> {
notes += "Running inside an Isolated Work Profile: genuine Play Store, Google accounts, isolated storage, and Widevine DRM work at native hardware speed."
"Isolated Work Profile (Active)"
}
kvmState == DeviceNodeState.ACCESSIBLE -> {
notes += "/dev/kvm is accessible; hardware-assisted guest VM execution may be available with a compatible guest image."
"KVM Guest Engine + Work Profile"
}
hasAvfApex && (hasManageVm || hasCustomVm) -> {
notes += "AVF permissions detected. Note: stock AVF still lacks a public third-party virtio-gpu Android guest display service; use Work Profile for Play Store & DRM apps."
"AVF Linux/Custom VM + Work Profile"
}
supportsManagedProfiles -> {
notes += "Direct /dev/kvm is restricted on non-rooted consumer firmware. For Play Store and DRM-protected offline video (e.g., Physics Wallah), Work Profile is the fastest legal isolated Android environment."
"Isolated Work Profile (Recommended)"
}
else -> {
notes += "Device reports no Work Profile feature and restricted hypervisor access. You can still use the packet-level VPN firewall and import custom disk images/configs."
"Firewall + External VM Config"
}
}

if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
notes += "Android 10+ enforces W^X SELinux rules preventing apps from execve()-ing arbitrary binaries placed in writable app storage."
}
if (NativeProbe.getPageSize() >= 16384L) {
notes += "16 KB memory page-size kernel detected. Native probe library is compiled with 16 KB alignment."
}
if (!isArm64) {
notes += "Non-ARM64 host ABI ($primaryAbi). ARM64 guest virtualization is unavailable."
}
if (hasAvfApex && !hasManageVm) {
notes += "AVF APEX present; grant permissions via ADB on supported Android 16/17 devices if experimenting with custom VMs."
}

return DeviceCapabilities(
manufacturer = Build.MANUFACTURER,
model = Build.MODEL,
androidVersion = Build.VERSION.RELEASE ?: "unknown",
apiLevel = Build.VERSION.SDK_INT,
primaryAbi = primaryAbi,
supportedAbis = supportedAbis,
isArm64 = isArm64,
cpuCores = cpuCores,
totalRamMb = totalRamMb,
availableRamMb = availRamMb,
internalFreeMb = freeMb,
internalTotalMb = totalStorageMb,
pageSizeBytes = NativeProbe.getPageSize(),
kernelRelease = NativeProbe.getKernelRelease(),
kvmState = kvmState,
gzvmState = gzvmState,
hypervisorVersion = hvVersion,
hypervisorVmSupported = hvVmSupported,
hasAvfApex = hasAvfApex,
hasManageVmPermission = hasManageVm,
hasCustomVmPermission = hasCustomVm,
supportsManagedProfiles = supportsManagedProfiles,
isRunningInManagedProfile = isManagedProfile,
isProfileOwner = isProfileOwner,
canProvisionManagedProfile = canProvision,
allocation = allocation,
recommendedEngine = recommendedEngine,
feasibilityNotes = notes
)
}

private fun isPackageInstalled(pm: PackageManager, packageName: String): Boolean {
return try {
if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
pm.getPackageInfo(packageName, PackageManager.PackageInfoFlags.of(0L))
} else {
@Suppress("DEPRECATION")
pm.getPackageInfo(packageName, 0)
}
true
} catch (_: PackageManager.NameNotFoundException) {
false
}
}
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/core/AppPrefs.kt", r"""
package com.droiddual.vm.core

import android.content.Context
import android.content.SharedPreferences

class AppPrefs(context: Context) {
private val prefs: SharedPreferences =
context.applicationContext.getSharedPreferences(PREF_NAME, Context.MODE_PRIVATE)

var virtualWifiEnabled: Boolean
get() = prefs.getBoolean(KEY_V_WIFI, true)
set(value) = prefs.edit().putBoolean(KEY_V_WIFI, value).apply()

var virtualMobileDataEnabled: Boolean
get() = prefs.getBoolean(KEY_V_DATA, true)
set(value) = prefs.edit().putBoolean(KEY_V_DATA, value).apply()

var strictWifiKillSwitch: Boolean
get() = prefs.getBoolean(KEY_STRICT_WIFI, true)
set(value) = prefs.edit().putBoolean(KEY_STRICT_WIFI, value).apply()

var firewallDesiredActive: Boolean
get() = prefs.getBoolean(KEY_FW_ACTIVE, false)
set(value) = prefs.edit().putBoolean(KEY_FW_ACTIVE, value).apply()

var blockedPackages: Set<String>
get() = prefs.getStringSet(KEY_BLOCKED_PKGS, emptySet())?.toSet() ?: emptySet()
set(value) = prefs.edit().putStringSet(KEY_BLOCKED_PKGS, value.toSet()).apply()

var vmVcpus: Int
get() = prefs.getInt(KEY_VM_VCPUS, 2)
set(value) = prefs.edit().putInt(KEY_VM_VCPUS, value).apply()

var vmRamMb: Int
get() = prefs.getInt(KEY_VM_RAM_MB, 1024)
set(value) = prefs.edit().putInt(KEY_VM_RAM_MB, value).apply()

var vmResolution: String
get() = prefs.getString(KEY_VM_RES, "720x1280") ?: "720x1280"
set(value) = prefs.edit().putString(KEY_VM_RES, value).apply()

var selectedGuestImage: String
get() = prefs.getString(KEY_GUEST_IMAGE, "") ?: ""
set(value) = prefs.edit().putString(KEY_GUEST_IMAGE, value).apply()

var gatewayPort: Int
get() = prefs.getInt(KEY_GW_PORT, 8118)
set(value) = prefs.edit().putInt(KEY_GW_PORT, value).apply()

fun setPackageBlocked(pkg: String, blocked: Boolean) {
val updated = blockedPackages.toMutableSet()
if (blocked) updated.add(pkg) else updated.remove(pkg)
blockedPackages = updated
}

fun hasAnyRuleRequiringVpn(): Boolean {
return !virtualWifiEnabled || !virtualMobileDataEnabled || blockedPackages.isNotEmpty()
}

companion object {
private const val PREF_NAME = "droiddual_prefs"
private const val KEY_V_WIFI = "virtual_wifi_enabled"
private const val KEY_V_DATA = "virtual_mobile_data_enabled"
private const val KEY_STRICT_WIFI = "strict_wifi_kill_switch"
private const val KEY_FW_ACTIVE = "firewall_desired_active"
private const val KEY_BLOCKED_PKGS = "blocked_packages"
private const val KEY_VM_VCPUS = "vm_vcpus"
private const val KEY_VM_RAM_MB = "vm_ram_mb"
private const val KEY_VM_RES = "vm_resolution"
private const val KEY_GUEST_IMAGE = "selected_guest_image"
private const val KEY_GW_PORT = "gateway_port"
}
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/core/NetworkPolicyEngine.kt", r"""
package com.droiddual.vm.core

enum class EffectiveNetState(val label: String) {
AVAILABLE("Available"),
BLOCKED_VIRTUAL_WIFI_OFF("Blocked (Virtual Wi-Fi OFF)"),
BLOCKED_VIRTUAL_DATA_OFF("Blocked (Virtual Data OFF)"),
BLOCKED_BOTH_OFF("Blocked (Virtual Radios OFF)"),
UNAVAILABLE_HOST_OFFLINE("Unavailable (Host Offline)")
}

data class NetworkPolicyInput(
val hostHasWifi: Boolean,
val hostHasCellular: Boolean,
val hostHasOtherValidated: Boolean,
val virtualWifiEnabled: Boolean,
val virtualMobileDataEnabled: Boolean,
val strictWifiKillSwitch: Boolean,
val blockedPackages: Set<String>
)

data class NetworkDecision(
val state: EffectiveNetState,
val blockAllApps: Boolean,
val packagesToSinkhole: Set<String>
)

object NetworkPolicyEngine {
fun evaluate(input: NetworkPolicyInput): NetworkDecision {
val hostOnline = input.hostHasWifi || input.hostHasCellular || input.hostHasOtherValidated

if (!input.virtualWifiEnabled && !input.virtualMobileDataEnabled) {
return NetworkDecision(
state = EffectiveNetState.BLOCKED_BOTH_OFF,
blockAllApps = true,
packagesToSinkhole = emptySet()
)
}

if (input.strictWifiKillSwitch && !input.virtualWifiEnabled) {
return NetworkDecision(
state = EffectiveNetState.BLOCKED_VIRTUAL_WIFI_OFF,
blockAllApps = true,
packagesToSinkhole = emptySet()
)
}

if (!hostOnline) {
return if (!input.virtualWifiEnabled) {
NetworkDecision(
state = EffectiveNetState.BLOCKED_VIRTUAL_WIFI_OFF,
blockAllApps = true,
packagesToSinkhole = emptySet()
)
} else {
NetworkDecision(
state = EffectiveNetState.UNAVAILABLE_HOST_OFFLINE,
blockAllApps = false,
packagesToSinkhole = input.blockedPackages
)
}
}

if (input.hostHasWifi && !input.virtualWifiEnabled) {
return NetworkDecision(
state = EffectiveNetState.BLOCKED_VIRTUAL_WIFI_OFF,
blockAllApps = true,
packagesToSinkhole = emptySet()
)
}

if (input.hostHasCellular && !input.hostHasWifi && !input.virtualMobileDataEnabled) {
return NetworkDecision(
state = EffectiveNetState.BLOCKED_VIRTUAL_DATA_OFF,
blockAllApps = true,
packagesToSinkhole = emptySet()
)
}

return NetworkDecision(
state = EffectiveNetState.AVAILABLE,
blockAllApps = false,
packagesToSinkhole = input.blockedPackages
)
}
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/core/ThermalMonitor.kt", r"""
package com.droiddual.vm.core

import android.content.Context
import android.os.Build
import android.os.PowerManager
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

data class ThermalSnapshot(
val statusLabel: String = "Normal",
val isThrottlingRecommended: Boolean = false,
val maxCpuTempC: Float? = null
)

class ThermalMonitor(context: Context) {
private val powerManager = context.getSystemService(PowerManager::class.java)
private val _state = MutableStateFlow(readSnapshot(currentStatusCode()))
val state: StateFlow<ThermalSnapshot> = _state.asStateFlow()

private var listenerRegistered = false
private val thermalListener: Any? = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
PowerManager.OnThermalStatusChangedListener { status ->
_state.value = readSnapshot(status)
}
} else {
null
}

fun start() {
_state.value = readSnapshot(currentStatusCode())
if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q && !listenerRegistered && thermalListener != null) {
runCatching {
powerManager?.addThermalStatusListener(
thermalListener as PowerManager.OnThermalStatusChangedListener
)
listenerRegistered = true
}
}
}

fun refreshTemp() {
_state.value = readSnapshot(currentStatusCode())
}

fun stop() {
if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q && listenerRegistered && thermalListener != null) {
runCatching {
powerManager?.removeThermalStatusListener(
thermalListener as PowerManager.OnThermalStatusChangedListener
)
}
listenerRegistered = false
}
}

private fun currentStatusCode(): Int {
return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
powerManager?.currentThermalStatus ?: PowerManager.THERMAL_STATUS_NONE
} else {
0
}
}

private fun readSnapshot(status: Int): ThermalSnapshot {
val milli = NativeProbe.getMaxCpuTempMilliC()
val tempC = if (milli > 0) milli / 1000f else null
val (label, throttle) = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
when (status) {
PowerManager.THERMAL_STATUS_NONE -> "Normal" to false
PowerManager.THERMAL_STATUS_LIGHT -> "Warm (Light)" to false
PowerManager.THERMAL_STATUS_MODERATE -> "Moderate Heat" to false
PowerManager.THERMAL_STATUS_SEVERE -> "Hot (Throttle VM)" to true
PowerManager.THERMAL_STATUS_CRITICAL -> "Critical (Reduce Load)" to true
PowerManager.THERMAL_STATUS_EMERGENCY,
PowerManager.THERMAL_STATUS_SHUTDOWN -> "Emergency (Pause VM)" to true
else -> "Normal" to false
}
} else {
val highTemp = (tempC ?: 0f) >= 65f
(if (highTemp) "Warm (Sensor)" else "Normal") to highTemp
}
return ThermalSnapshot(label, throttle, tempC)
}
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/net/PacketResponder.kt", r"""
package com.droiddual.vm.net

object PacketResponder {
private const val PROTO_TCP = 6
private const val PROTO_UDP = 17
private const val PROTO_ICMPV4 = 1
private const val PROTO_ICMPV6 = 58
private const val FLAG_FIN = 0x01
private const val FLAG_SYN = 0x02
private const val FLAG_RST = 0x04
private const val FLAG_ACK = 0x10

fun buildRejection(inBuf: ByteArray, length: Int, outBuf: ByteArray): Int {
if (length < 20 || outBuf.size < 1280) return 0
val version = (inBuf[0].toInt() ushr 4) and 0x0F
return when (version) {
4 -> handleIpv4(inBuf, length, outBuf)
6 -> handleIpv6(inBuf, length, outBuf)
else -> 0
}
}

private fun handleIpv4(inBuf: ByteArray, length: Int, outBuf: ByteArray): Int {
val ihl = (inBuf[0].toInt() and 0x0F) * 4
if (ihl < 20 || ihl > length) return 0
val totalLen = readU16(inBuf, 2)
if (totalLen < ihl || totalLen > length) return 0

val fragField = readU16(inBuf, 6)
if ((fragField and 0x1FFF) != 0) return 0

return when (inBuf[9].toInt() and 0xFF) {
PROTO_TCP -> buildIpv4TcpRst(inBuf, ihl, totalLen, outBuf)
PROTO_UDP -> buildIpv4IcmpUnreachable(inBuf, ihl, totalLen, outBuf)
else -> 0
}
}

private fun buildIpv4TcpRst(inBuf: ByteArray, ihl: Int, totalLen: Int, outBuf: ByteArray): Int {
if (totalLen < ihl + 20) return 0
val tcpHeaderLen = ((inBuf[ihl + 12].toInt() ushr 4) and 0x0F) * 4
if (tcpHeaderLen < 20 || ihl + tcpHeaderLen > totalLen) return 0

val inFlags = inBuf[ihl + 13].toInt() and 0xFF
if ((inFlags and FLAG_RST) != 0) return 0

val inSeq = readU32(inBuf, ihl + 4)
val inAck = readU32(inBuf, ihl + 8)
val payloadLen = totalLen - ihl - tcpHeaderLen
val synBit = if ((inFlags and FLAG_SYN) != 0) 1L else 0L
val finBit = if ((inFlags and FLAG_FIN) != 0) 1L else 0L

val outSeq: Long
val outAck: Long
val outFlags: Int
if ((inFlags and FLAG_ACK) != 0) {
outSeq = inAck
outAck = 0L
outFlags = FLAG_RST
} else {
outSeq = 0L
outAck = (inSeq + payloadLen + synBit + finBit) and 0xFFFFFFFFL
outFlags = FLAG_RST or FLAG_ACK
}

outBuf.fill(0, 0, 40)
outBuf[0] = 0x45.toByte()
writeU16(outBuf, 2, 40)
outBuf[8] = 64.toByte()
outBuf[9] = PROTO_TCP.toByte()
System.arraycopy(inBuf, 16, outBuf, 12, 4)
System.arraycopy(inBuf, 12, outBuf, 16, 4)
val ipSum = internetChecksum(outBuf, 0, 20)
writeU16(outBuf, 10, ipSum)

outBuf[20] = inBuf[ihl + 2]
outBuf[21] = inBuf[ihl + 3]
outBuf[22] = inBuf[ihl]
outBuf[23] = inBuf[ihl + 1]
writeU32(outBuf, 24, outSeq)
writeU32(outBuf, 28, outAck)
outBuf[32] = 0x50.toByte()
outBuf[33] = outFlags.toByte()

val tcpSum = tcpOrIcmp6ChecksumIpv4(outBuf, 12, 16, PROTO_TCP, 20, outBuf, 20)
writeU16(outBuf, 36, tcpSum)
return 40
}

private fun buildIpv4IcmpUnreachable(inBuf: ByteArray, ihl: Int, totalLen: Int, outBuf: ByteArray): Int {
if (totalLen < ihl + 8) return 0
val quotedLen = minOf(ihl + 8, totalLen, outBuf.size - 28)
val icmpLen = 8 + quotedLen
val replyTotalLen = 20 + icmpLen

outBuf.fill(0, 0, replyTotalLen)
outBuf[0] = 0x45.toByte()
writeU16(outBuf, 2, replyTotalLen)
outBuf[8] = 64.toByte()
outBuf[9] = PROTO_ICMPV4.toByte()
System.arraycopy(inBuf, 16, outBuf, 12, 4)
System.arraycopy(inBuf, 12, outBuf, 16, 4)
writeU16(outBuf, 10, internetChecksum(outBuf, 0, 20))

outBuf[20] = 3.toByte()
outBuf[21] = 3.toByte()
System.arraycopy(inBuf, 0, outBuf, 28, quotedLen)
writeU16(outBuf, 22, internetChecksum(outBuf, 20, icmpLen))
return replyTotalLen
}

private fun handleIpv6(inBuf: ByteArray, length: Int, outBuf: ByteArray): Int {
if (length < 40) return 0
val dstFirstByte = inBuf[24].toInt() and 0xFF
if (dstFirstByte == 0xFF) return 0

val payloadLen = readU16(inBuf, 4)
if (40 + payloadLen > length) return 0
val nextHeader = inBuf[6].toInt() and 0xFF

return when (nextHeader) {
PROTO_TCP -> buildIpv6TcpRst(inBuf, payloadLen, outBuf)
PROTO_UDP -> buildIpv6IcmpUnreachable(inBuf, 40 + payloadLen, outBuf)
else -> 0
}
}

private fun buildIpv6TcpRst(inBuf: ByteArray, ipv6PayloadLen: Int, outBuf: ByteArray): Int {
if (ipv6PayloadLen < 20) return 0
val tcpHeaderLen = ((inBuf[52].toInt() ushr 4) and 0x0F) * 4
if (tcpHeaderLen < 20 || tcpHeaderLen > ipv6PayloadLen) return 0

val inFlags = inBuf[53].toInt() and 0xFF
if ((inFlags and FLAG_RST) != 0) return 0

val inSeq = readU32(inBuf, 44)
val inAck = readU32(inBuf, 48)
val dataLen = ipv6PayloadLen - tcpHeaderLen
val synBit = if ((inFlags and FLAG_SYN) != 0) 1L else 0L
val finBit = if ((inFlags and FLAG_FIN) != 0) 1L else 0L

val outSeq: Long
val outAck: Long
val outFlags: Int
if ((inFlags and FLAG_ACK) != 0) {
outSeq = inAck
outAck = 0L
outFlags = FLAG_RST
} else {
outSeq = 0L
outAck = (inSeq + dataLen + synBit + finBit) and 0xFFFFFFFFL
outFlags = FLAG_RST or FLAG_ACK
}

outBuf.fill(0, 0, 60)
outBuf[0] = 0x60.toByte()
writeU16(outBuf, 4, 20)
outBuf[6] = PROTO_TCP.toByte()
outBuf[7] = 64.toByte()
System.arraycopy(inBuf, 24, outBuf, 8, 16)
System.arraycopy(inBuf, 8, outBuf, 24, 16)

outBuf[40] = inBuf[42]
outBuf[41] = inBuf[43]
outBuf[42] = inBuf[40]
outBuf[43] = inBuf[41]
writeU32(outBuf, 44, outSeq)
writeU32(outBuf, 48, outAck)
outBuf[52] = 0x50.toByte()
outBuf[53] = outFlags.toByte()

val sum = pseudoHeaderChecksumIpv6(outBuf, 8, 24, PROTO_TCP, 20, outBuf, 40)
writeU16(outBuf, 56, sum)
return 60
}

private fun buildIpv6IcmpUnreachable(inBuf: ByteArray, origLen: Int, outBuf: ByteArray): Int {
if (origLen < 48) return 0
val maxQuoted = minOf(origLen, 1232, outBuf.size - 48)
val icmpLen = 8 + maxQuoted
val totalLen = 40 + icmpLen

outBuf.fill(0, 0, totalLen)
outBuf[0] = 0x60.toByte()
writeU16(outBuf, 4, icmpLen)
outBuf[6] = PROTO_ICMPV6.toByte()
outBuf[7] = 64.toByte()
System.arraycopy(inBuf, 24, outBuf, 8, 16)
System.arraycopy(inBuf, 8, outBuf, 24, 16)

outBuf[40] = 1.toByte()
outBuf[41] = 4.toByte()
System.arraycopy(inBuf, 0, outBuf, 48, maxQuoted)
val sum = pseudoHeaderChecksumIpv6(outBuf, 8, 24, PROTO_ICMPV6, icmpLen, outBuf, 40)
writeU16(outBuf, 42, sum)
return totalLen
}

fun internetChecksum(data: ByteArray, offset: Int, length: Int): Int {
var sum = 0L
var i = offset
val end = offset + length
while (i + 1 < end) {
sum += (((data[i].toInt() and 0xFF) shl 8) or (data[i + 1].toInt() and 0xFF)).toLong()
i += 2
}
if (i < end) {
sum += ((data[i].toInt() and 0xFF) shl 8).toLong()
}
return foldChecksum(sum)
}

private fun tcpOrIcmp6ChecksumIpv4(
ipBuf: ByteArray,
srcOff: Int,
dstOff: Int,
proto: Int,
l4Len: Int,
l4Buf: ByteArray,
l4Off: Int
): Int {
var sum = 0L
sum += readU16(ipBuf, srcOff).toLong()
sum += readU16(ipBuf, srcOff + 2).toLong()
sum += readU16(ipBuf, dstOff).toLong()
sum += readU16(ipBuf, dstOff + 2).toLong()
sum += proto.toLong()
sum += l4Len.toLong()
sum += sumWords(l4Buf, l4Off, l4Len)
return foldChecksum(sum)
}

private fun pseudoHeaderChecksumIpv6(
ipBuf: ByteArray,
srcOff: Int,
dstOff: Int,
nextHeader: Int,
upperLen: Int,
upperBuf: ByteArray,
upperOff: Int
): Int {
var sum = 0L
var i = 0
while (i < 16) {
sum += readU16(ipBuf, srcOff + i).toLong()
sum += readU16(ipBuf, dstOff + i).toLong()
i += 2
}
sum += ((upperLen ushr 16) and 0xFFFF).toLong()
sum += (upperLen and 0xFFFF).toLong()
sum += nextHeader.toLong()
sum += sumWords(upperBuf, upperOff, upperLen)
return foldChecksum(sum)
}

private fun sumWords(data: ByteArray, offset: Int, length: Int): Long {
var sum = 0L
var i = offset
val end = offset + length
while (i + 1 < end) {
sum += (((data[i].toInt() and 0xFF) shl 8) or (data[i + 1].toInt() and 0xFF)).toLong()
i += 2
}
if (i < end) {
sum += ((data[i].toInt() and 0xFF) shl 8).toLong()
}
return sum
}

private fun foldChecksum(initialSum: Long): Int {
var sum = initialSum
while ((sum shr 16) != 0L) {
sum = (sum and 0xFFFFL) + (sum shr 16)
}
return (sum.inv() and 0xFFFFL).toInt()
}

fun readU16(buf: ByteArray, off: Int): Int =
((buf[off].toInt() and 0xFF) shl 8) or (buf[off + 1].toInt() and 0xFF)

fun writeU16(buf: ByteArray, off: Int, value: Int) {
buf[off] = ((value ushr 8) and 0xFF).toByte()
buf[off + 1] = (value and 0xFF).toByte()
}

fun readU32(buf: ByteArray, off: Int): Long =
((buf[off].toLong() and 0xFFL) shl 24) or
((buf[off + 1].toLong() and 0xFFL) shl 16) or
((buf[off + 2].toLong() and 0xFFL) shl 8) or
(buf[off + 3].toLong() and 0xFFL)

fun writeU32(buf: ByteArray, off: Int, value: Long) {
buf[off] = ((value ushr 24) and 0xFFL).toByte()
buf[off + 1] = ((value ushr 16) and 0xFFL).toByte()
buf[off + 2] = ((value ushr 8) and 0xFFL).toByte()
buf[off + 3] = (value and 0xFFL).toByte()
}
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/net/VirtualFirewallVpnService.kt", r"""
package com.droiddual.vm.net

import android.app.Notification
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.VpnService
import android.os.Build
import android.os.ParcelFileDescriptor
import androidx.core.app.NotificationCompat
import com.droiddual.vm.DroidDualApp
import com.droiddual.vm.MainActivity
import com.droiddual.vm.core.AppPrefs
import com.droiddual.vm.core.EffectiveNetState
import com.droiddual.vm.core.NetworkPolicyEngine
import com.droiddual.vm.core.NetworkPolicyInput
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import java.io.FileInputStream
import java.io.FileOutputStream
import java.io.IOException
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicLong

data class FirewallStatus(
val tunnelActive: Boolean = false,
val effectiveState: EffectiveNetState = EffectiveNetState.AVAILABLE,
val blockAllActive: Boolean = false,
val blockedAppCount: Int = 0,
val hostHasWifi: Boolean = false,
val hostHasCellular: Boolean = false,
val blockedPackets: Long = 0L,
val blockedBytes: Long = 0L,
val lastError: String? = null
)

object FirewallRuntimeState {
private val _state = MutableStateFlow(FirewallStatus())
val state: StateFlow<FirewallStatus> = _state.asStateFlow()

internal fun update(transform: (FirewallStatus) -> FirewallStatus) {
_state.value = transform(_state.value)
}
}

class VirtualFirewallVpnService : VpnService() {
private lateinit var prefs: AppPrefs
private var connectivityManager: ConnectivityManager? = null
private var tunInterface: ParcelFileDescriptor? = null
private var readerThread: Thread? = null
private val running = AtomicBoolean(false)
private var activeSignature: String = ""
private var callbackRegistered = false

private val blockedPackets = AtomicLong(0L)
private val blockedBytes = AtomicLong(0L)

private val networkCallback = object : ConnectivityManager.NetworkCallback() {
override fun onAvailable(network: Network) = applyPolicyInternal()
override fun onLost(network: Network) = applyPolicyInternal()
override fun onCapabilitiesChanged(network: Network, caps: NetworkCapabilities) = applyPolicyInternal()
}

override fun onCreate() {
super.onCreate()
prefs = AppPrefs(this)
connectivityManager = getSystemService(ConnectivityManager::class.java)
registerCallbackSafely()
}

override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
when (intent?.action) {
ACTION_STOP -> {
prefs.firewallDesiredActive = false
teardownTunnel()
stopForegroundCompat()
stopSelf()
return START_NOT_STICKY
}
else -> {
prefs.firewallDesiredActive = true
promoteForeground("Virtual firewall monitoring active")
applyPolicyInternal()
}
}
return START_STICKY
}

override fun onRevoke() {
prefs.firewallDesiredActive = false
teardownTunnel()
FirewallRuntimeState.update { it.copy(tunnelActive = false, lastError = "VPN permission revoked") }
stopForegroundCompat()
stopSelf()
}

override fun onDestroy() {
teardownTunnel()
unregisterCallbackSafely()
super.onDestroy()
}

private fun registerCallbackSafely() {
if (callbackRegistered) return
runCatching {
connectivityManager?.registerDefaultNetworkCallback(networkCallback)
callbackRegistered = true
}
}

private fun unregisterCallbackSafely() {
if (!callbackRegistered) return
runCatching {
connectivityManager?.unregisterNetworkCallback(networkCallback)
}
callbackRegistered = false
}

@Synchronized
private fun applyPolicyInternal() {
val (hostWifi, hostCell, hostOther) = queryHostConnectivity(connectivityManager)
val input = NetworkPolicyInput(
hostHasWifi = hostWifi,
hostHasCellular = hostCell,
hostHasOtherValidated = hostOther,
virtualWifiEnabled = prefs.virtualWifiEnabled,
virtualMobileDataEnabled = prefs.virtualMobileDataEnabled,
strictWifiKillSwitch = prefs.strictWifiKillSwitch,
blockedPackages = prefs.blockedPackages
)
val decision = NetworkPolicyEngine.evaluate(input)

val needTunnel = decision.blockAllApps || decision.packagesToSinkhole.isNotEmpty()
if (!needTunnel) {
teardownTunnel()
FirewallRuntimeState.update {
it.copy(
tunnelActive = false,
effectiveState = decision.state,
blockAllActive = false,
blockedAppCount = 0,
hostHasWifi = hostWifi,
hostHasCellular = hostCell,
lastError = null
)
}
promoteForeground("Virtual internet: ${decision.state.label}")
return
}

val sortedPkgs = decision.packagesToSinkhole.sorted()
val sig = "${decision.blockAllApps}|${sortedPkgs.joinToString(",")}"
if (tunInterface != null && sig == activeSignature && running.get()) {
FirewallRuntimeState.update {
it.copy(
tunnelActive = true,
effectiveState = decision.state,
blockAllActive = decision.blockAllApps,
blockedAppCount = sortedPkgs.size,
hostHasWifi = hostWifi,
hostHasCellular = hostCell
)
}
return
}

teardownTunnel()

val builder = Builder()
.setSession("DroidDual Virtual Firewall")
.setMtu(1500)
.addAddress("198.18.0.1", 32)
.addAddress("fd00:db8::1", 128)
.addRoute("0.0.0.0", 0)
.addRoute("::", 0)
.addDnsServer("192.0.2.1")
.addDnsServer("2001:db8::1")
.setBlocking(true)

var addedApps = 0
if (decision.blockAllApps) {
try {
builder.addDisallowedApplication(packageName)
} catch (_: PackageManager.NameNotFoundException) {
}
} else {
for (pkg in sortedPkgs) {
if (pkg == packageName) continue
try {
builder.addAllowedApplication(pkg)
addedApps++
} catch (_: PackageManager.NameNotFoundException) {
}
}
if (addedApps == 0) {
FirewallRuntimeState.update {
it.copy(
tunnelActive = false,
effectiveState = decision.state,
blockAllActive = false,
blockedAppCount = 0,
hostHasWifi = hostWifi,
hostHasCellular = hostCell,
lastError = null
)
}
return
}
}

val pfd = try {
builder.establish()
} catch (e: Exception) {
FirewallRuntimeState.update {
it.copy(tunnelActive = false, lastError = e.message ?: "Failed to establish VPN tunnel")
}
return
}

if (pfd == null) {
FirewallRuntimeState.update {
it.copy(tunnelActive = false, lastError = "VPN establish() returned null. Re-grant VPN permission.")
}
return
}

tunInterface = pfd
activeSignature = sig
running.set(true)

val thread = Thread({ runSinkholeLoop(pfd) }, "DroidDual-Sinkhole")
thread.isDaemon = true
readerThread = thread
thread.start()

val summary = if (decision.blockAllApps) {
"Blocking ALL virtual apps (${decision.state.label})"
} else {
"Blocking $addedApps app(s)"
}
promoteForeground(summary)

FirewallRuntimeState.update {
it.copy(
tunnelActive = true,
effectiveState = decision.state,
blockAllActive = decision.blockAllApps,
blockedAppCount = if (decision.blockAllApps) -1 else addedApps,
hostHasWifi = hostWifi,
hostHasCellular = hostCell,
lastError = null
)
}
}

private fun runSinkholeLoop(pfd: ParcelFileDescriptor) {
val inBuf = ByteArray(4096)
val outBuf = ByteArray(1500)
var lastPublishMs = 0L

try {
FileInputStream(pfd.fileDescriptor).use { input ->
FileOutputStream(pfd.fileDescriptor).use { output ->
while (running.get() && !Thread.currentThread().isInterrupted) {
val read = input.read(inBuf)
if (read <= 0) {
if (read < 0) break
continue
}
val pkts = blockedPackets.incrementAndGet()
val bytes = blockedBytes.addAndGet(read.toLong())

val respLen = PacketResponder.buildRejection(inBuf, read, outBuf)
if (respLen > 0) {
runCatching { output.write(outBuf, 0, respLen) }
}

val now = System.currentTimeMillis()
if (now - lastPublishMs >= 500L) {
lastPublishMs = now
FirewallRuntimeState.update {
it.copy(blockedPackets = pkts, blockedBytes = bytes)
}
}
}
}
}
} catch (_: IOException) {
} finally {
FirewallRuntimeState.update {
it.copy(
blockedPackets = blockedPackets.get(),
blockedBytes = blockedBytes.get()
)
}
}
}

@Synchronized
private fun teardownTunnel() {
running.set(false)
activeSignature = ""
val pfd = tunInterface
tunInterface = null
runCatching { pfd?.close() }
val t = readerThread
readerThread = null
t?.interrupt()
}

private fun promoteForeground(text: String) {
val notif = buildNotification(text)
runCatching {
if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
startForeground(NOTIF_ID, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
} else {
startForeground(NOTIF_ID, notif)
}
}
}

private fun stopForegroundCompat() {
if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) {
stopForeground(STOP_FOREGROUND_REMOVE)
} else {
@Suppress("DEPRECATION")
stopForeground(true)
}
}

private fun buildNotification(text: String): Notification {
val openIntent = Intent(this, MainActivity::class.java)
val piFlags = PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
val openPi = PendingIntent.getActivity(this, 0, openIntent, piFlags)

val stopIntent = Intent(this, VirtualFirewallVpnService::class.java).apply {
action = ACTION_STOP
}
val stopPi = PendingIntent.getService(this, 1, stopIntent, piFlags)

return NotificationCompat.Builder(this, DroidDualApp.CHANNEL_VPN)
.setSmallIcon(android.R.drawable.stat_sys_warning)
.setContentTitle("DroidDual Virtual Firewall")
.setContentText(text)
.setOngoing(true)
.setOnlyAlertOnce(true)
.setContentIntent(openPi)
.addAction(0, "Stop", stopPi)
.build()
}

companion object {
const val ACTION_APPLY = "com.droiddual.vm.ACTION_APPLY_FIREWALL"
const val ACTION_STOP = "com.droiddual.vm.ACTION_STOP_FIREWALL"
private const val NOTIF_ID = 2001

fun queryHostConnectivity(cm: ConnectivityManager?): Triple<Boolean, Boolean, Boolean> {
val active = cm?.activeNetwork ?: return Triple(false, false, false)
val caps = cm.getNetworkCapabilities(active) ?: return Triple(false, false, false)
val hasNet = caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
if (!hasNet) return Triple(false, false, false)
val wifi = caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)
val cell = caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)
val other = !wifi && !cell && (
caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET) ||
caps.hasTransport(NetworkCapabilities.TRANSPORT_BLUETOOTH)
)
return Triple(wifi, cell, other)
}

fun requestApply(context: Context) {
if (prepare(context) != null) return
val intent = Intent(context, VirtualFirewallVpnService::class.java).apply {
action = ACTION_APPLY
}
runCatching {
if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
context.startForegroundService(intent)
} else {
context.startService(intent)
}
}
}

fun requestStop(context: Context) {
val intent = Intent(context, VirtualFirewallVpnService::class.java).apply {
action = ACTION_STOP
}
runCatching { context.startService(intent) }
}
}
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/net/VirtualNetGateway.kt", r"""
package com.droiddual.vm.net

import com.droiddual.vm.core.EffectiveNetState
import com.droiddual.vm.core.NetworkPolicyEngine
import com.droiddual.vm.core.NetworkPolicyInput
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import java.io.BufferedInputStream
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.io.OutputStream
import java.net.InetAddress
import java.net.ServerSocket
import java.net.Socket
import java.net.URI
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicLong

data class GatewaySnapshot(
val running: Boolean = false,
val port: Int = 8118,
val allowedByPolicy: Boolean = true,
val activeConnections: Int = 0,
val txBytes: Long = 0L,
val rxBytes: Long = 0L,
val blockedAttempts: Long = 0L,
val lastError: String? = null
)

object VirtualNetGateway {
private const val MAX_CONNS = 64
private val _state = MutableStateFlow(GatewaySnapshot())
val state: StateFlow<GatewaySnapshot> = _state.asStateFlow()

private val running = AtomicBoolean(false)
private val allowedByPolicy = AtomicBoolean(true)
private val activeConns = AtomicInteger(0)
private val txBytes = AtomicLong(0L)
private val rxBytes = AtomicLong(0L)
private val blockedAttempts = AtomicLong(0L)

private var serverSocket: ServerSocket? = null
private var acceptThread: Thread? = null
private val openSockets = ConcurrentHashMap.newKeySet<Socket>()
private val pool = Executors.newCachedThreadPool { r ->
Thread(r, "DroidDual-GW").apply { isDaemon = true }
}

@Synchronized
fun start(port: Int, initialPolicy: NetworkPolicyInput) {
if (running.get()) {
applyPolicy(initialPolicy)
return
}
val safePort = port.coerceIn(1024, 65535)
applyPolicy(initialPolicy)
try {
val srv = ServerSocket(safePort, 32, InetAddress.getLoopbackAddress())
srv.reuseAddress = true
serverSocket = srv
running.set(true)
acceptThread = Thread({ acceptLoop(srv) }, "DroidDual-GW-Accept").apply {
isDaemon = true
start()
}
publish(lastError = null, port = safePort)
} catch (e: Exception) {
running.set(false)
publish(lastError = e.message ?: "Unable to start gateway", port = safePort)
}
}

@Synchronized
fun stop() {
running.set(false)
runCatching { serverSocket?.close() }
serverSocket = null
acceptThread?.interrupt()
acceptThread = null
revokeAllSockets()
publish(lastError = null)
}

fun applyPolicy(policy: NetworkPolicyInput) {
val decision = NetworkPolicyEngine.evaluate(policy)
val allowed = decision.state == EffectiveNetState.AVAILABLE && !decision.blockAllApps
allowedByPolicy.set(allowed)
if (!allowed) {
revokeAllSockets()
}
publish(lastError = _state.value.lastError)
}

private fun revokeAllSockets() {
val snapshot = openSockets.toList()
openSockets.clear()
for (s in snapshot) {
runCatching { s.close() }
}
}

private fun acceptLoop(srv: ServerSocket) {
while (running.get() && !srv.isClosed) {
val client = try {
srv.accept()
} catch (_: Exception) {
break
}
if (!client.inetAddress.isLoopbackAddress) {
runCatching { client.close() }
continue
}
if (!allowedByPolicy.get() || activeConns.get() >= MAX_CONNS) {
blockedAttempts.incrementAndGet()
runCatching {
client.getOutputStream().write(
"HTTP/1.1 503 Service Unavailable\r\nConnection: close\r\n\r\n".toByteArray()
)
}
runCatching { client.close() }
publish()
continue
}
openSockets.add(client)
activeConns.incrementAndGet()
publish()
pool.execute { handleClient(client) }
}
}

private fun handleClient(client: Socket) {
var upstream: Socket? = null
try {
client.soTimeout = 15_000
val input = BufferedInputStream(client.getInputStream())
val out = client.getOutputStream()

val headerBytes = readHeaderBlock(input) ?: return
val headerText = String(headerBytes, Charsets.ISO_8859_1)
val lines = headerText.split("\r\n")
if (lines.isEmpty()) return
val parts = lines[0].split(" ")
if (parts.size < 3) return

val method = parts[0].uppercase()
val target = parts[1]

if (!allowedByPolicy.get()) {
blockedAttempts.incrementAndGet()
out.write("HTTP/1.1 503 Virtual Internet Blocked\r\nConnection: close\r\n\r\n".toByteArray())
return
}

if (method == "CONNECT") {
val (host, port) = parseHostPort(target, 443) ?: return
val up = Socket(host, port)
up.soTimeout = 30_000
upstream = up
openSockets.add(up)
out.write("HTTP/1.1 200 Connection Established\r\n\r\n".toByteArray())
out.flush()
relayBidirectional(input, out, up)
} else {
val uri = runCatching { URI(target) }.getOrNull() ?: return
val host = uri.host ?: return
val port = if (uri.port in 1..65535) uri.port else 80
val path = (uri.rawPath?.ifEmpty { "/" } ?: "/") +
(if (uri.rawQuery != null) "?${uri.rawQuery}" else "")

val up = Socket(host, port)
up.soTimeout = 30_000
upstream = up
openSockets.add(up)
val upOut = up.getOutputStream()
val rebuilt = buildString {
append("$method $path ${parts[2]}\r\n")
for (i in 1 until lines.size) {
val ln = lines[i]
if (ln.isEmpty()) continue
if (ln.startsWith("Proxy-Connection:", ignoreCase = true)) continue
append("$ln\r\n")
}
append("Connection: close\r\n\r\n")
}
val reqBytes = rebuilt.toByteArray(Charsets.ISO_8859_1)
upOut.write(reqBytes)
upOut.flush()
txBytes.addAndGet(reqBytes.size.toLong())
relayBidirectional(input, out, up)
}
} catch (_: Exception) {
} finally {
openSockets.remove(client)
upstream?.let { openSockets.remove(it) }
runCatching { upstream?.close() }
runCatching { client.close() }
activeConns.updateAndGet { (it - 1).coerceAtLeast(0) }
publish()
}
}

private fun relayBidirectional(clientIn: BufferedInputStream, clientOut: OutputStream, upstream: Socket) {
val upIn = upstream.getInputStream()
val upOut = upstream.getOutputStream()
val t = pool.submit {
pump(clientIn, upOut, txBytes)
}
try {
pump(upIn, clientOut, rxBytes)
} finally {
t.cancel(true)
}
}

private fun pump(src: InputStream, dst: OutputStream, counter: AtomicLong) {
val buf = ByteArray(8192)
try {
while (allowedByPolicy.get() && running.get()) {
val n = src.read(buf)
if (n <= 0) break
dst.write(buf, 0, n)
dst.flush()
counter.addAndGet(n.toLong())
}
} catch (_: Exception) {
}
}

private fun readHeaderBlock(input: BufferedInputStream): ByteArray? {
val out = ByteArrayOutputStream(512)
var state = 0
while (out.size() < 16_384) {
val b = input.read()
if (b < 0) return null
out.write(b)
state = when {
state == 0 && b == '\r'.code -> 1
state == 1 && b == '\n'.code -> 2
state == 2 && b == '\r'.code -> 3
state == 3 && b == '\n'.code -> return out.toByteArray()
b == '\r'.code -> 1
else -> 0
}
}
return null
}

private fun parseHostPort(raw: String, defaultPort: Int): Pair<String, Int>? {
val trimmed = raw.trim()
if (trimmed.isEmpty()) return null
if (trimmed.startsWith("[")) {
val close = trimmed.indexOf(']')
if (close < 0) return null
val host = trimmed.substring(1, close)
val rest = trimmed.substring(close + 1)
val port = if (rest.startsWith(":")) rest.substring(1).toIntOrNull() ?: defaultPort else defaultPort
return if (port in 1..65535) host to port else null
}
val colon = trimmed.lastIndexOf(':')
if (colon < 0) return trimmed to defaultPort
val host = trimmed.substring(0, colon)
val port = trimmed.substring(colon + 1).toIntOrNull() ?: return null
return if (host.isNotEmpty() && port in 1..65535) host to port else null
}

private fun publish(lastError: String? = _state.value.lastError, port: Int = _state.value.port) {
_state.value = GatewaySnapshot(
running = running.get(),
port = port,
allowedByPolicy = allowedByPolicy.get(),
activeConnections = activeConns.get().coerceAtLeast(0),
txBytes = txBytes.get(),
rxBytes = rxBytes.get(),
blockedAttempts = blockedAttempts.get(),
lastError = lastError
)
}
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/storage/VirtualDiskManager.kt", r"""
package com.droiddual.vm.storage

import android.content.Context
import android.net.Uri
import android.os.StatFs
import java.io.BufferedInputStream
import java.io.BufferedOutputStream
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.io.RandomAccessFile
import java.security.MessageDigest
import java.util.zip.ZipEntry
import java.util.zip.ZipInputStream
import java.util.zip.ZipOutputStream

data class GuestDiskFile(
val name: String,
val path: String,
val sizeBytes: Long,
val lastModifiedMs: Long
)

data class StorageSnapshot(
val imagesBytes: Long = 0L,
val dataBytes: Long = 0L,
val cacheBytes: Long = 0L,
val hostFreeBytes: Long = 0L,
val hostTotalBytes: Long = 0L,
val images: List<GuestDiskFile> = emptyList()
)

class VirtualDiskManager(private val context: Context) {
private val rootDir = File(context.filesDir, "virtual_env").apply { mkdirs() }
val imagesDir = File(rootDir, "images").apply { mkdirs() }
val dataDir = File(rootDir, "data").apply { mkdirs() }
val cacheDir = File(rootDir, "cache").apply { mkdirs() }
val binDir = File(rootDir, "bin").apply { mkdirs() }

fun snapshot(): StorageSnapshot {
val stat = StatFs(rootDir.path)
val imageFiles = (imagesDir.listFiles()?.toList() ?: emptyList())
.filter { it.isFile && !it.name.endsWith(".tmp") }
.sortedBy { it.name.lowercase() }
.map { GuestDiskFile(it.name, it.absolutePath, it.length(), it.lastModified()) }
return StorageSnapshot(
imagesBytes = dirSize(imagesDir),
dataBytes = dirSize(dataDir),
cacheBytes = dirSize(cacheDir),
hostFreeBytes = stat.availableBytes,
hostTotalBytes = stat.totalBytes,
images = imageFiles
)
}

fun createSparseRawDisk(rawName: String, sizeMb: Long): Result<GuestDiskFile> {
return runCatching {
val safeName = sanitizeName(rawName)
val finalName = if (safeName.endsWith(".img") || safeName.endsWith(".raw")) safeName else "$safeName.img"
val target = File(imagesDir, finalName)
val targetBytes = sizeMb.coerceIn(64L, 16_384L) * 1024L * 1024L
val stat = StatFs(imagesDir.path)
require(stat.availableBytes > 512L * 1024L * 1024L) {
"Low host storage: at least 512 MB free space required."
}
require(!target.exists()) { "Disk '$finalName' already exists." }
RandomAccessFile(target, "rw").use { raf ->
raf.setLength(targetBytes)
}
GuestDiskFile(target.name, target.absolutePath, target.length(), target.lastModified())
}
}

fun importGuestImage(uri: Uri, preferredName: String): Result<Pair<GuestDiskFile, String>> {
return runCatching {
val safeName = sanitizeName(preferredName)
val tmp = File(imagesDir, "$safeName.tmp")
val dest = File(imagesDir, safeName)
val digest = MessageDigest.getInstance("SHA-256")
val buf = ByteArray(64 * 1024)

val input = context.contentResolver.openInputStream(uri)
?: throw IllegalStateException("Could not open selected file.")

try {
BufferedInputStream(input, buf.size).use { bis ->
BufferedOutputStream(FileOutputStream(tmp), buf.size).use { bos ->
while (true) {
val n = bis.read(buf)
if (n <= 0) break
digest.update(buf, 0, n)
bos.write(buf, 0, n)
}
bos.flush()
}
}
if (dest.exists()) dest.delete()
if (!tmp.renameTo(dest)) {
throw IllegalStateException("Atomic rename failed while saving guest image.")
}
} catch (e: Exception) {
if (tmp.exists()) tmp.delete()
throw e
}

val shaHex = digest.digest().joinToString("") { "%02x".format(it) }
GuestDiskFile(dest.name, dest.absolutePath, dest.length(), dest.lastModified()) to shaHex
}
}

fun deleteImage(name: String): Boolean {
val safe = sanitizeName(name)
val f = File(imagesDir, safe)
return f.exists() && f.isFile && f.delete()
}

fun clearCacheOnly(): Long {
val before = dirSize(cacheDir)
deleteChildren(cacheDir)
return before
}

fun exportBackup(destUri: Uri): Result<Long> {
return runCatching {
val out = context.contentResolver.openOutputStream(destUri)
?: throw IllegalStateException("Cannot write backup archive.")
var bytesWritten = 0L
val buf = ByteArray(32 * 1024)
ZipOutputStream(BufferedOutputStream(out)).use { zos ->
bytesWritten += zipDirectory(zos, dataDir, "data", buf)
val prefsFile = File(context.applicationInfo.dataDir, "shared_prefs/droiddual_prefs.xml")
if (prefsFile.exists() && prefsFile.isFile) {
zos.putNextEntry(ZipEntry("prefs/droiddual_prefs.xml"))
FileInputStream(prefsFile).use { fis ->
while (true) {
val n = fis.read(buf)
if (n <= 0) break
zos.write(buf, 0, n)
bytesWritten += n
}
}
zos.closeEntry()
}
}
bytesWritten
}
}

fun restoreBackup(srcUri: Uri): Result<Int> {
return runCatching {
val input = context.contentResolver.openInputStream(srcUri)
?: throw IllegalStateException("Cannot open backup archive.")
var restoredFiles = 0
val canonicalData = dataDir.canonicalPath + File.separator
val buf = ByteArray(32 * 1024)

ZipInputStream(BufferedInputStream(input)).use { zis ->
while (true) {
val entry = zis.nextEntry ?: break
val entryName = entry.name
if (entry.isDirectory) {
zis.closeEntry()
continue
}
when {
entryName.startsWith("data/") -> {
val rel = entryName.removePrefix("data/")
val outFile = File(dataDir, rel)
if (!outFile.canonicalPath.startsWith(canonicalData)) {
zis.closeEntry()
throw SecurityException("Blocked unsafe path in backup archive: $entryName")
}
outFile.parentFile?.mkdirs()
BufferedOutputStream(FileOutputStream(outFile)).use { bos ->
while (true) {
val n = zis.read(buf)
if (n <= 0) break
bos.write(buf, 0, n)
}
}
restoredFiles++
}
entryName == "prefs/droiddual_prefs.xml" -> {
val prefDest = File(context.applicationInfo.dataDir, "shared_prefs/droiddual_prefs.xml")
prefDest.parentFile?.mkdirs()
BufferedOutputStream(FileOutputStream(prefDest)).use { bos ->
while (true) {
val n = zis.read(buf)
if (n <= 0) break
bos.write(buf, 0, n)
}
}
restoredFiles++
}
}
zis.closeEntry()
}
}
restoredFiles
}
}

private fun zipDirectory(zos: ZipOutputStream, dir: File, prefix: String, buf: ByteArray): Long {
var total = 0L
val files = dir.listFiles() ?: return 0L
for (f in files) {
val entryPath = "$prefix/${f.name}"
if (f.isDirectory) {
total += zipDirectory(zos, f, entryPath, buf)
} else if (f.isFile) {
zos.putNextEntry(ZipEntry(entryPath))
FileInputStream(f).use { fis ->
while (true) {
val n = fis.read(buf)
if (n <= 0) break
zos.write(buf, 0, n)
total += n
}
}
zos.closeEntry()
}
}
return total
}

private fun dirSize(dir: File): Long {
var total = 0L
val files = dir.listFiles() ?: return 0L
for (f in files) {
total += if (f.isDirectory) dirSize(f) else f.length()
}
return total
}

private fun deleteChildren(dir: File) {
val files = dir.listFiles() ?: return
for (f in files) {
if (f.isDirectory) deleteChildren(f)
f.delete()
}
}

private fun sanitizeName(raw: String): String {
val base = raw.trim().substringAfterLast('/').substringAfterLast('\\')
val clean = base.replace(Regex("[^A-Za-z0-9._-]"), "_")
return clean.ifBlank { "guest_disk.img" }
}
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/vm/VmEngineManager.kt", r"""
package com.droiddual.vm.vm

import android.content.Context
import android.os.Build
import com.droiddual.vm.core.DeviceCapabilities
import com.droiddual.vm.core.DeviceNodeState
import com.droiddual.vm.storage.VirtualDiskManager
import java.io.File

data class VmPreflightResult(
val canStartQemuNow: Boolean,
val qemuBinaryPath: String?,
val guestImagePath: String?,
val blockers: List<String>,
val adbAvfGrantCommand: String
)

object VmEngineManager {
fun preflight(
context: Context,
caps: DeviceCapabilities,
diskManager: VirtualDiskManager,
selectedImageName: String
): VmPreflightResult {
val blockers = mutableListOf<String>()

val nativeQemu = File(context.applicationInfo.nativeLibraryDir, "libqemu_system_aarch64.so")
val localQemu = File(diskManager.binDir, "qemu-system-aarch64")
val qemuBin = when {
nativeQemu.exists() && nativeQemu.canExecute() -> nativeQemu.absolutePath
localQemu.exists() && localQemu.canExecute() -> localQemu.absolutePath
else -> null
}

if (qemuBin == null) {
blockers += "No executable QEMU ARM64 binary found. Android 10+ (API ${Build.VERSION.SDK_INT}) blocks execve() of arbitrary binaries in writable app storage (W^X SELinux policy)."
}

val imgFile = if (selectedImageName.isNotBlank()) {
File(diskManager.imagesDir, selectedImageName).takeIf { it.exists() && it.isFile }
} else {
diskManager.imagesDir.listFiles()?.firstOrNull {
it.isFile && (it.name.endsWith(".img") || it.name.endsWith(".qcow2"))
}
}

if (imgFile == null) {
blockers += "No guest OS disk image (.img/.qcow2) imported in Storage & VM."
}

if (caps.kvmState != DeviceNodeState.ACCESSIBLE && !caps.hasManageVmPermission) {
blockers += "Hardware virtualization (/dev/kvm or AVF permission) is unavailable; software TCG emulation would be 10x-30x slower and unsuitable for HD video lectures."
}

val adbCmd = "adb shell pm grant ${context.packageName} android.permission.MANAGE_VIRTUAL_MACHINE && " +
"adb shell pm grant ${context.packageName} android.permission.USE_CUSTOM_VIRTUAL_MACHINE"

return VmPreflightResult(
canStartQemuNow = qemuBin != null && imgFile != null,
qemuBinaryPath = qemuBin,
guestImagePath = imgFile?.absolutePath,
blockers = blockers,
adbAvfGrantCommand = adbCmd
)
}

fun buildQemuCommand(
qemuBin: String,
imagePath: String,
vcpus: Int,
ramMb: Int,
kvmAccessible: Boolean,
networkEnabled: Boolean
): List<String> {
val accel = if (kvmAccessible) "kvm" else "tcg,thread=multi"
val format = if (imagePath.endsWith(".qcow2", ignoreCase = true)) "qcow2" else "raw"
val netArg = if (networkEnabled) {
"user,id=net0"
} else {
"user,id=net0,restrict=on"
}
return listOf(
qemuBin,
"-machine", "virt",
"-cpu", if (kvmAccessible) "host" else "cortex-a57",
"-accel", accel,
"-smp", vcpus.coerceIn(1, 6).toString(),
"-m", ramMb.coerceIn(256, 6144).toString(),
"-drive", "file=$imagePath,if=virtio,format=$format",
"-netdev", netArg,
"-device", "virtio-net-pci,netdev=net0",
"-nographic",
"-serial", "stdio"
)
}
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/vm/VmRuntimeService.kt", r"""
package com.droiddual.vm.vm

import android.app.Notification
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import com.droiddual.vm.DroidDualApp
import com.droiddual.vm.MainActivity
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import java.io.BufferedReader
import java.io.InputStreamReader
import java.util.ArrayDeque

enum class VmRunState(val label: String) {
STOPPED("Stopped"),
STARTING("Starting"),
RUNNING("Running"),
ERROR("Error / Blocked")
}

data class VmRuntimeSnapshot(
val status: VmRunState = VmRunState.STOPPED,
val lastMessage: String = "Idle",
val consoleLines: List<String> = emptyList()
)

object VmRuntimeState {
private const val MAX_LINES = 150
private val ring = ArrayDeque<String>(MAX_LINES)
private val _state = MutableStateFlow(VmRuntimeSnapshot())
val state: StateFlow<VmRuntimeSnapshot> = _state.asStateFlow()

@Synchronized
fun log(line: String) {
if (ring.size >= MAX_LINES) ring.removeFirst()
ring.addLast(line)
_state.value = _state.value.copy(consoleLines = ring.toList())
}

@Synchronized
fun updateStatus(status: VmRunState, message: String) {
_state.value = _state.value.copy(status = status, lastMessage = message)
}
}

class VmRuntimeService : Service() {
@Volatile
private var process: Process? = null
private var logThread: Thread? = null

override fun onBind(intent: Intent?): IBinder? = null

override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
when (intent?.action) {
ACTION_START -> {
val cmd = intent.getStringArrayListExtra(EXTRA_CMD)
if (cmd.isNullOrEmpty()) {
VmRuntimeState.updateStatus(VmRunState.ERROR, "Empty launch command.")
stopSelf()
return START_NOT_STICKY
}
promoteForeground("Starting guest VM runtime...")
startProcess(cmd)
}
ACTION_STOP -> {
stopProcess()
stopForegroundCompat()
stopSelf()
}
ACTION_RESTART -> {
val cmd = intent.getStringArrayListExtra(EXTRA_CMD)
stopProcess()
if (!cmd.isNullOrEmpty()) {
promoteForeground("Restarting guest VM runtime...")
startProcess(cmd)
} else {
stopForegroundCompat()
stopSelf()
}
}
}
return START_NOT_STICKY
}

override fun onDestroy() {
stopProcess()
super.onDestroy()
}

override fun onLowMemory() {
super.onLowMemory()
VmRuntimeState.log("[HOST] onLowMemory signal received; stopping non-essential VM process.")
stopProcess()
}

private fun startProcess(cmd: List<String>) {
stopProcess()
VmRuntimeState.updateStatus(VmRunState.STARTING, "Launching: ${cmd.firstOrNull()}")
VmRuntimeState.log("[VM] Exec: ${cmd.joinToString(" ")}")
try {
val proc = ProcessBuilder(cmd)
.redirectErrorStream(true)
.start()
process = proc
VmRuntimeState.updateStatus(VmRunState.RUNNING, "Guest process active")
promoteForeground("Guest VM running")

logThread = Thread({
try {
BufferedReader(InputStreamReader(proc.inputStream)).use { reader ->
while (!Thread.currentThread().isInterrupted) {
val line = reader.readLine() ?: break
VmRuntimeState.log(line)
}
}
val code = proc.waitFor()
VmRuntimeState.log("[VM] Exited with code $code")
VmRuntimeState.updateStatus(VmRunState.STOPPED, "Exited ($code)")
} catch (_: InterruptedException) {
VmRuntimeState.log("[VM] Interrupted")
} catch (e: Exception) {
VmRuntimeState.log("[VM] Stream error: ${e.message}")
VmRuntimeState.updateStatus(VmRunState.ERROR, e.message ?: "Process failed")
} finally {
process = null
stopForegroundCompat()
stopSelf()
}
}, "DroidDual-VM-Console").apply {
isDaemon = true
start()
}
} catch (e: Exception) {
VmRuntimeState.log("[VM] Launch blocked/failed: ${e.message}")
VmRuntimeState.updateStatus(VmRunState.ERROR, e.message ?: "Launch failed")
stopForegroundCompat()
stopSelf()
}
}

private fun stopProcess() {
val p = process
process = null
logThread?.interrupt()
logThread = null
if (p != null) {
runCatching { p.destroy() }
runCatching {
Thread.sleep(200)
if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && p.isAlive) {
p.destroyForcibly()
}
}
}
if (VmRuntimeState.state.value.status == VmRunState.RUNNING ||
VmRuntimeState.state.value.status == VmRunState.STARTING
) {
VmRuntimeState.updateStatus(VmRunState.STOPPED, "Stopped cleanly")
}
}

private fun promoteForeground(text: String) {
val openPi = PendingIntent.getActivity(
this,
0,
Intent(this, MainActivity::class.java),
PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
)
val notif: Notification = NotificationCompat.Builder(this, DroidDualApp.CHANNEL_VM)
.setSmallIcon(android.R.drawable.stat_sys_data_bluetooth)
.setContentTitle("DroidDual VM Runtime")
.setContentText(text)
.setOngoing(true)
.setContentIntent(openPi)
.build()
runCatching {
if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
startForeground(NOTIF_ID, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
} else {
startForeground(NOTIF_ID, notif)
}
}
}

private fun stopForegroundCompat() {
if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) {
stopForeground(STOP_FOREGROUND_REMOVE)
} else {
@Suppress("DEPRECATION")
stopForeground(true)
}
}

companion object {
const val ACTION_START = "com.droiddual.vm.VM_START"
const val ACTION_STOP = "com.droiddual.vm.VM_STOP"
const val ACTION_RESTART = "com.droiddual.vm.VM_RESTART"
const val EXTRA_CMD = "extra_cmd"
private const val NOTIF_ID = 2002

fun start(context: Context, cmd: List<String>) {
val intent = Intent(context, VmRuntimeService::class.java).apply {
action = ACTION_START
putStringArrayListExtra(EXTRA_CMD, ArrayList(cmd))
}
if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
context.startForegroundService(intent)
} else {
context.startService(intent)
}
}

fun stop(context: Context) {
val intent = Intent(context, VmRuntimeService::class.java).apply {
action = ACTION_STOP
}
runCatching { context.startService(intent) }
}
}
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/profile/DroidDualDeviceAdminReceiver.kt", r"""
package com.droiddual.vm.profile

import android.app.admin.DeviceAdminReceiver
import android.app.admin.DevicePolicyManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import com.droiddual.vm.MainActivity

class DroidDualDeviceAdminReceiver : DeviceAdminReceiver() {
override fun onProfileProvisioningComplete(context: Context, intent: Intent) {
val dpm = context.getSystemService(DevicePolicyManager::class.java) ?: return
val admin = ComponentName(context, DroidDualDeviceAdminReceiver::class.java)
runCatching {
dpm.setProfileName(admin, "DroidDual Space")
dpm.setProfileEnabled(admin)
}
val launch = Intent(context, MainActivity::class.java).apply {
addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP)
}
runCatching { context.startActivity(launch) }
}
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/profile/WorkProfileController.kt", r"""
package com.droiddual.vm.profile

import android.app.admin.DevicePolicyManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.provider.Settings

object WorkProfileController {
fun buildProvisionIntent(context: Context): Intent {
val admin = ComponentName(context, DroidDualDeviceAdminReceiver::class.java)
return Intent(DevicePolicyManager.ACTION_PROVISION_MANAGED_PROFILE).apply {
putExtra(DevicePolicyManager.EXTRA_PROVISIONING_DEVICE_ADMIN_COMPONENT_NAME, admin)
putExtra(DevicePolicyManager.EXTRA_PROVISIONING_SKIP_ENCRYPTION, false)
}
}

fun openPlayStore(context: Context): Boolean {
val intent = context.packageManager.getLaunchIntentForPackage("com.android.vending")
?: return false
intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
return runCatching {
context.startActivity(intent)
true
}.getOrDefault(false)
}

fun openWorkSettings(context: Context): Boolean {
val intent = Intent(Settings.ACTION_SETTINGS).apply {
addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
}
return runCatching {
context.startActivity(intent)
true
}.getOrDefault(false)
}
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/profile/InstalledAppRepo.kt", r"""
package com.droiddual.vm.profile

import android.Manifest
import android.content.Context
import android.content.pm.ApplicationInfo
import android.content.pm.PackageManager
import android.os.Build

data class InstalledAppEntry(
val packageName: String,
val label: String,
val isSystemApp: Boolean,
val hasInternetPermission: Boolean
)

object InstalledAppRepo {
fun loadInstalledApps(context: Context, includeSystem: Boolean): List<InstalledAppEntry> {
val pm = context.packageManager
val selfPkg = context.packageName
val infos: List<ApplicationInfo> = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
pm.getInstalledApplications(
PackageManager.ApplicationInfoFlags.of(PackageManager.GET_META_DATA.toLong())
)
} else {
@Suppress("DEPRECATION")
pm.getInstalledApplications(PackageManager.GET_META_DATA)
}

return infos.asSequence()
.filter { it.packageName != selfPkg }
.map { info ->
val isSystem = (info.flags and ApplicationInfo.FLAG_SYSTEM) != 0
val hasNet = pm.checkPermission(
Manifest.permission.INTERNET,
info.packageName
) == PackageManager.PERMISSION_GRANTED
InstalledAppEntry(
packageName = info.packageName,
label = runCatching { pm.getApplicationLabel(info).toString() }
.getOrDefault(info.packageName),
isSystemApp = isSystem,
hasInternetPermission = hasNet
)
}
.filter { it.hasInternetPermission && (includeSystem || !it.isSystemApp) }
.distinctBy { it.packageName }
.sortedBy { it.label.lowercase() }
.toList()
}
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/receiver/BootReceiver.kt", r"""
package com.droiddual.vm.receiver

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import com.droiddual.vm.core.AppPrefs
import com.droiddual.vm.net.VirtualFirewallVpnService

class BootReceiver : BroadcastReceiver() {
override fun onReceive(context: Context, intent: Intent) {
val action = intent.action ?: return
if (action == Intent.ACTION_BOOT_COMPLETED || action == Intent.ACTION_MY_PACKAGE_REPLACED) {
val prefs = AppPrefs(context)
if (prefs.firewallDesiredActive && prefs.hasAnyRuleRequiringVpn()) {
runCatching { VirtualFirewallVpnService.requestApply(context) }
}
}
}
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/ui/theme/Theme.kt", r"""
package com.droiddual.vm.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

private val DarkColors = darkColorScheme(
primary = Color(0xFF38BDF8),
onPrimary = Color(0xFF082F49),
secondary = Color(0xFF22C55E),
onSecondary = Color(0xFF052E16),
tertiary = Color(0xFFF59E0B),
error = Color(0xFFF87171),
background = Color(0xFF0B1120),
onBackground = Color(0xFFE2E8F0),
surface = Color(0xFF111827),
onSurface = Color(0xFFE2E8F0),
surfaceVariant = Color(0xFF1E293B),
onSurfaceVariant = Color(0xFF94A3B8)
)

@Composable
fun DroidDualTheme(content: @Composable () -> Unit) {
MaterialTheme(
colorScheme = DarkColors,
content = content
)
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/ui/MainViewModel.kt", r"""
package com.droiddual.vm.ui

import android.app.Application
import android.net.ConnectivityManager
import android.net.Uri
import android.net.VpnService
import android.provider.OpenableColumns
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.droiddual.vm.core.AppPrefs
import com.droiddual.vm.core.CapabilityDetector
import com.droiddual.vm.core.DeviceCapabilities
import com.droiddual.vm.core.DeviceNodeState
import com.droiddual.vm.core.EffectiveNetState
import com.droiddual.vm.core.NetworkPolicyEngine
import com.droiddual.vm.core.NetworkPolicyInput
import com.droiddual.vm.core.ThermalMonitor
import com.droiddual.vm.core.ThermalSnapshot
import com.droiddual.vm.net.FirewallRuntimeState
import com.droiddual.vm.net.FirewallStatus
import com.droiddual.vm.net.GatewaySnapshot
import com.droiddual.vm.net.VirtualFirewallVpnService
import com.droiddual.vm.net.VirtualNetGateway
import com.droiddual.vm.profile.InstalledAppEntry
import com.droiddual.vm.profile.InstalledAppRepo
import com.droiddual.vm.storage.StorageSnapshot
import com.droiddual.vm.storage.VirtualDiskManager
import com.droiddual.vm.vm.VmEngineManager
import com.droiddual.vm.vm.VmPreflightResult
import com.droiddual.vm.vm.VmRuntimeService
import com.droiddual.vm.vm.VmRuntimeSnapshot
import com.droiddual.vm.vm.VmRuntimeState
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class UiState(
val caps: DeviceCapabilities? = null,
val thermal: ThermalSnapshot = ThermalSnapshot(),
val storage: StorageSnapshot = StorageSnapshot(),
val preflight: VmPreflightResult? = null,
val firewall: FirewallStatus = FirewallStatus(),
val gateway: GatewaySnapshot = GatewaySnapshot(),
val vmRuntime: VmRuntimeSnapshot = VmRuntimeSnapshot(),
val virtualWifiEnabled: Boolean = true,
val virtualMobileDataEnabled: Boolean = true,
val strictWifiKillSwitch: Boolean = true,
val effectiveNetState: EffectiveNetState = EffectiveNetState.AVAILABLE,
val hostHasWifi: Boolean = false,
val hostHasCellular: Boolean = false,
val blockedPackages: Set<String> = emptySet(),
val apps: List<InstalledAppEntry> = emptyList(),
val appsLoading: Boolean = false,
val showSystemApps: Boolean = false,
val searchQuery: String = "",
val vmVcpus: Int = 2,
val vmRamMb: Int = 1024,
val vmResolution: String = "720x1280",
val selectedGuestImage: String = "",
val bannerMessage: String? = null
)

class MainViewModel(application: Application) : AndroidViewModel(application) {
private val appCtx = application.applicationContext
private val prefs = AppPrefs(appCtx)
private val diskManager = VirtualDiskManager(appCtx)
private val thermalMonitor = ThermalMonitor(appCtx)
private val cm = appCtx.getSystemService(ConnectivityManager::class.java)

private val _uiState = MutableStateFlow(
UiState(
virtualWifiEnabled = prefs.virtualWifiEnabled,
virtualMobileDataEnabled = prefs.virtualMobileDataEnabled,
strictWifiKillSwitch = prefs.strictWifiKillSwitch,
blockedPackages = prefs.blockedPackages,
vmVcpus = prefs.vmVcpus,
vmRamMb = prefs.vmRamMb,
vmResolution = prefs.vmResolution,
selectedGuestImage = prefs.selectedGuestImage
)
)
val uiState: StateFlow<UiState> = _uiState.asStateFlow()

init {
thermalMonitor.start()
viewModelScope.launch {
thermalMonitor.state.collect { t -> _uiState.update { it.copy(thermal = t) } }
}
viewModelScope.launch {
FirewallRuntimeState.state.collect { f -> _uiState.update { it.copy(firewall = f) } }
}
viewModelScope.launch {
VirtualNetGateway.state.collect { g -> _uiState.update { it.copy(gateway = g) } }
}
viewModelScope.launch {
VmRuntimeState.state.collect { v -> _uiState.update { it.copy(vmRuntime = v) } }
}
refreshAll()
refreshInstalledApps()
}

override fun onCleared() {
thermalMonitor.stop()
super.onCleared()
}

fun clearBanner() {
_uiState.update { it.copy(bannerMessage = null) }
}

fun setBanner(msg: String) {
_uiState.update { it.copy(bannerMessage = msg) }
}

fun refreshAll() {
viewModelScope.launch(Dispatchers.Default) {
thermalMonitor.refreshTemp()
val caps = CapabilityDetector.detect(appCtx)
val storage = diskManager.snapshot()

val safeVcpus = prefs.vmVcpus.coerceIn(1, caps.allocation.safeMaxVcpus)
val safeRam = prefs.vmRamMb.coerceIn(256, caps.allocation.safeMaxRamMb)
if (safeVcpus != prefs.vmVcpus) prefs.vmVcpus = safeVcpus
if (safeRam != prefs.vmRamMb) prefs.vmRamMb = safeRam

val preflight = VmEngineManager.preflight(appCtx, caps, diskManager, prefs.selectedGuestImage)
val (hWifi, hCell, hOther) = VirtualFirewallVpnService.queryHostConnectivity(cm)
val decision = NetworkPolicyEngine.evaluate(currentPolicyInput(hWifi, hCell, hOther))

_uiState.update {
it.copy(
caps = caps,
storage = storage,
preflight = preflight,
hostHasWifi = hWifi,
hostHasCellular = hCell,
effectiveNetState = decision.state,
vmVcpus = safeVcpus,
vmRamMb = safeRam,
vmResolution = prefs.vmResolution,
selectedGuestImage = prefs.selectedGuestImage
)
}
}
}

fun refreshInstalledApps() {
val includeSys = _uiState.value.showSystemApps
_uiState.update { it.copy(appsLoading = true) }
viewModelScope.launch(Dispatchers.Default) {
val loaded = InstalledAppRepo.loadInstalledApps(appCtx, includeSys)
_uiState.update { it.copy(apps = loaded, appsLoading = false) }
}
}

fun setShowSystemApps(show: Boolean) {
_uiState.update { it.copy(showSystemApps = show) }
refreshInstalledApps()
}

fun setSearchQuery(query: String) {
_uiState.update { it.copy(searchQuery = query) }
}

fun toggleVirtualWifi(enabled: Boolean) {
prefs.virtualWifiEnabled = enabled
syncNetworkPolicies()
}

fun toggleVirtualMobileData(enabled: Boolean) {
prefs.virtualMobileDataEnabled = enabled
syncNetworkPolicies()
}

fun toggleStrictKillSwitch(enabled: Boolean) {
prefs.strictWifiKillSwitch = enabled
syncNetworkPolicies()
}

fun toggleAppInternet(packageName: String, allowInternet: Boolean) {
prefs.setPackageBlocked(packageName, blocked = !allowInternet)
syncNetworkPolicies()
}

fun isVpnPrepared(): Boolean = VpnService.prepare(appCtx) == null

fun applyFirewallNow() {
if (VpnService.prepare(appCtx) != null) {
setBanner("Grant VPN permission first so the local firewall can block traffic.")
return
}
prefs.firewallDesiredActive = true
VirtualFirewallVpnService.requestApply(appCtx)
setBanner("Firewall policy applied.")
}

fun stopFirewall() {
VirtualFirewallVpnService.requestStop(appCtx)
setBanner("Firewall stopped. All apps can now reach the host network directly.")
}

fun toggleGateway(enable: Boolean) {
viewModelScope.launch(Dispatchers.IO) {
val (hWifi, hCell, hOther) = VirtualFirewallVpnService.queryHostConnectivity(cm)
val policy = currentPolicyInput(hWifi, hCell, hOther)
if (enable) {
VirtualNetGateway.start(prefs.gatewayPort, policy)
setBanner("Local gateway listening on 127.0.0.1:${prefs.gatewayPort}")
} else {
VirtualNetGateway.stop()
setBanner("Local gateway stopped.")
}
}
}

fun updateVmConfig(vcpus: Int, ramMb: Int, resolution: String) {
val maxV = _uiState.value.caps?.allocation?.safeMaxVcpus ?: 4
val maxR = _uiState.value.caps?.allocation?.safeMaxRamMb ?: 2048
val clampedV = vcpus.coerceIn(1, maxV)
val clampedR = (ramMb / 128 * 128).coerceIn(256, maxR)
prefs.vmVcpus = clampedV
prefs.vmRamMb = clampedR
prefs.vmResolution = resolution
_uiState.update { it.copy(vmVcpus = clampedV, vmRamMb = clampedR, vmResolution = resolution) }
}

fun selectGuestImage(name: String) {
prefs.selectedGuestImage = name
_uiState.update { it.copy(selectedGuestImage = name) }
refreshAll()
}

fun createSparseDisk(sizeMb: Long) {
viewModelScope.launch(Dispatchers.IO) {
val name = "guest_disk_${sizeMb}MB.img"
val result = diskManager.createSparseRawDisk(name, sizeMb)
result.onSuccess {
prefs.selectedGuestImage = it.name
setBanner("Created persistent sparse disk: ${it.name}")
}.onFailure {
setBanner("Disk creation failed: ${it.message}")
}
refreshAll()
}
}

fun importGuestImage(uri: Uri) {
viewModelScope.launch(Dispatchers.IO) {
val name = queryDisplayName(uri) ?: "imported_guest.img"
val res = diskManager.importGuestImage(uri, name)
res.onSuccess { (file, sha) ->
prefs.selectedGuestImage = file.name
setBanner("Imported ${file.name} (SHA-256: ${sha.take(12)}...)")
}.onFailure {
setBanner("Import failed: ${it.message}")
}
refreshAll()
}
}

fun deleteGuestImage(name: String) {
viewModelScope.launch(Dispatchers.IO) {
if (diskManager.deleteImage(name)) {
if (prefs.selectedGuestImage == name) prefs.selectedGuestImage = ""
setBanner("Deleted image $name")
} else {
setBanner("Could not delete $name")
}
refreshAll()
}
}

fun clearCacheOnly() {
viewModelScope.launch(Dispatchers.IO) {
val freed = diskManager.clearCacheOnly()
setBanner("Cleared cache (${formatBytes(freed)}). App data & lectures preserved.")
refreshAll()
}
}

fun exportBackup(destUri: Uri) {
viewModelScope.launch(Dispatchers.IO) {
diskManager.exportBackup(destUri)
.onSuccess { setBanner("Backup exported (${formatBytes(it)}).") }
.onFailure { setBanner("Backup failed: ${it.message}") }
}
}

fun restoreBackup(srcUri: Uri) {
viewModelScope.launch(Dispatchers.IO) {
diskManager.restoreBackup(srcUri)
.onSuccess {
setBanner("Restored $it file(s). Restart app if saved toggles look unchanged.")
_uiState.update { st ->
st.copy(
virtualWifiEnabled = prefs.virtualWifiEnabled,
virtualMobileDataEnabled = prefs.virtualMobileDataEnabled,
strictWifiKillSwitch = prefs.strictWifiKillSwitch,
blockedPackages = prefs.blockedPackages
)
}
syncNetworkPolicies()
}
.onFailure { setBanner("Restore failed: ${it.message}") }
refreshAll()
}
}

fun startVmEngine() {
val state = _uiState.value
val caps = state.caps ?: return
val pre = state.preflight ?: return
if (!pre.canStartQemuNow || pre.qemuBinaryPath == null || pre.guestImagePath == null) {
setBanner("VM preflight blocked: import a guest image and see VM & Disk tab for QEMU/AVF requirements.")
return
}
val cmd = VmEngineManager.buildQemuCommand(
qemuBin = pre.qemuBinaryPath,
imagePath = pre.guestImagePath,
vcpus = state.vmVcpus,
ramMb = state.vmRamMb,
kvmAccessible = caps.kvmState == DeviceNodeState.ACCESSIBLE,
networkEnabled = state.effectiveNetState == EffectiveNetState.AVAILABLE
)
runCatching { VmRuntimeService.start(appCtx, cmd) }
.onFailure { setBanner("Could not start VM service: ${it.message}") }
}

fun stopVmEngine() {
VmRuntimeService.stop(appCtx)
setBanner("VM runtime stop signal sent.")
}

private fun syncNetworkPolicies() {
val (hWifi, hCell, hOther) = VirtualFirewallVpnService.queryHostConnectivity(cm)
val input = currentPolicyInput(hWifi, hCell, hOther)
val decision = NetworkPolicyEngine.evaluate(input)
_uiState.update {
it.copy(
virtualWifiEnabled = prefs.virtualWifiEnabled,
virtualMobileDataEnabled = prefs.virtualMobileDataEnabled,
strictWifiKillSwitch = prefs.strictWifiKillSwitch,
blockedPackages = prefs.blockedPackages,
hostHasWifi = hWifi,
hostHasCellular = hCell,
effectiveNetState = decision.state
)
}
viewModelScope.launch(Dispatchers.IO) {
VirtualNetGateway.applyPolicy(input)
}
if (VpnService.prepare(appCtx) == null && (prefs.firewallDesiredActive || prefs.hasAnyRuleRequiringVpn())) {
VirtualFirewallVpnService.requestApply(appCtx)
}
}

private fun currentPolicyInput(hWifi: Boolean, hCell: Boolean, hOther: Boolean) =
NetworkPolicyInput(
hostHasWifi = hWifi,
hostHasCellular = hCell,
hostHasOtherValidated = hOther,
virtualWifiEnabled = prefs.virtualWifiEnabled,
virtualMobileDataEnabled = prefs.virtualMobileDataEnabled,
strictWifiKillSwitch = prefs.strictWifiKillSwitch,
blockedPackages = prefs.blockedPackages
)

private fun queryDisplayName(uri: Uri): String? {
return runCatching {
appCtx.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)
?.use { cursor ->
if (cursor.moveToFirst()) cursor.getString(0) else null
}
}.getOrNull()
}
}

fun formatBytes(bytes: Long): String {
if (bytes < 1024L) return "$bytes B"
val kb = bytes / 1024.0
if (kb < 1024.0) return "%.1f KB".format(kb)
val mb = kb / 1024.0
if (mb < 1024.0) return "%.1f MB".format(mb)
return "%.2f GB".format(mb / 1024.0)
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/ui/DroidDualScreen.kt", r"""
package com.droiddual.vm.ui

import android.Manifest
import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.pm.PackageManager
import android.net.VpnService
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.Apps
import androidx.compose.material.icons.rounded.Backup
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.ContentCopy
import androidx.compose.material.icons.rounded.Dashboard
import androidx.compose.material.icons.rounded.Delete
import androidx.compose.material.icons.rounded.DeleteSweep
import androidx.compose.material.icons.rounded.ErrorOutline
import androidx.compose.material.icons.rounded.FolderOpen
import androidx.compose.material.icons.rounded.Info
import androidx.compose.material.icons.rounded.Memory
import androidx.compose.material.icons.rounded.PhoneAndroid
import androidx.compose.material.icons.rounded.PlayArrow
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Restore
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material.icons.rounded.Security
import androidx.compose.material.icons.rounded.Settings
import androidx.compose.material.icons.rounded.Shield
import androidx.compose.material.icons.rounded.SignalCellularAlt
import androidx.compose.material.icons.rounded.SignalCellularOff
import androidx.compose.material.icons.rounded.Stop
import androidx.compose.material.icons.rounded.Storage
import androidx.compose.material.icons.rounded.Terminal
import androidx.compose.material.icons.rounded.Thermostat
import androidx.compose.material.icons.rounded.Warning
import androidx.compose.material.icons.rounded.Wifi
import androidx.compose.material.icons.rounded.WifiOff
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Slider
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.droiddual.vm.core.EffectiveNetState
import com.droiddual.vm.profile.InstalledAppEntry
import com.droiddual.vm.profile.WorkProfileController
import com.droiddual.vm.vm.VmRunState
import kotlin.math.roundToInt

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DroidDualAppScreen(viewModel: MainViewModel) {
val state by viewModel.uiState.collectAsStateWithLifecycle()
val context = LocalContext.current
val snackbarHostState = remember { SnackbarHostState() }
var selectedTab by rememberSaveable { mutableIntStateOf(0) }

val notifLauncher = rememberLauncherForActivityResult(
ActivityResultContracts.RequestPermission()
) { }

val vpnLauncher = rememberLauncherForActivityResult(
ActivityResultContracts.StartActivityForResult()
) { result ->
if (result.resultCode == Activity.RESULT_OK) {
viewModel.applyFirewallNow()
} else {
viewModel.setBanner("VPN permission denied; firewall cannot block apps.")
}
}

val provisionLauncher = rememberLauncherForActivityResult(
ActivityResultContracts.StartActivityForResult()
) { result ->
if (result.resultCode == Activity.RESULT_OK) {
viewModel.setBanner("Isolated Work Profile created! Open DroidDual inside Work tab.")
} else {
viewModel.setBanner("Work Profile setup canceled or blocked by device policy.")
}
viewModel.refreshAll()
}

val importImageLauncher = rememberLauncherForActivityResult(
ActivityResultContracts.OpenDocument()
) { uri -> uri?.let { viewModel.importGuestImage(it) } }

val exportBackupLauncher = rememberLauncherForActivityResult(
ActivityResultContracts.CreateDocument("application/zip")
) { uri -> uri?.let { viewModel.exportBackup(it) } }

val restoreBackupLauncher = rememberLauncherForActivityResult(
ActivityResultContracts.OpenDocument()
) { uri -> uri?.let { viewModel.restoreBackup(it) } }

LaunchedEffect(Unit) {
if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
val granted = ContextCompat.checkSelfPermission(
context,
Manifest.permission.POST_NOTIFICATIONS
) == PackageManager.PERMISSION_GRANTED
if (!granted) {
notifLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
}
}
}

LaunchedEffect(state.bannerMessage) {
val msg = state.bannerMessage ?: return@LaunchedEffect
snackbarHostState.showSnackbar(msg)
viewModel.clearBanner()
}

val requestFirewallEnable: () -> Unit = {
val prep = VpnService.prepare(context)
if (prep != null) {
vpnLauncher.launch(prep)
} else {
viewModel.applyFirewallNow()
}
}

Scaffold(
topBar = {
TopAppBar(
title = {
Column {
Text("DroidDual VM", fontWeight = FontWeight.Bold)
val modeText = if (state.caps?.isRunningInManagedProfile == true) {
"Inside Isolated Work Profile"
} else {
"Host Controller Mode"
}
Text(
modeText,
style = MaterialTheme.typography.labelSmall,
color = MaterialTheme.colorScheme.onSurfaceVariant
)
}
},
actions = {
IconButton(onClick = { viewModel.refreshAll(); viewModel.refreshInstalledApps() }) {
Icon(Icons.Rounded.Refresh, contentDescription = "Refresh")
}
},
colors = TopAppBarDefaults.topAppBarColors(
containerColor = MaterialTheme.colorScheme.surface
)
)
},
snackbarHost = { SnackbarHost(snackbarHostState) },
bottomBar = {
NavigationBar {
NavigationBarItem(
selected = selectedTab == 0,
onClick = { selectedTab = 0 },
icon = { Icon(Icons.Rounded.Dashboard, contentDescription = "Dashboard") },
label = { Text("Home") }
)
NavigationBarItem(
selected = selectedTab == 1,
onClick = { selectedTab = 1 },
icon = { Icon(Icons.Rounded.Wifi, contentDescription = "Network") },
label = { Text("Network") }
)
NavigationBarItem(
selected = selectedTab == 2,
onClick = { selectedTab = 2 },
icon = { Icon(Icons.Rounded.Storage, contentDescription = "Storage & VM") },
label = { Text("VM & Disk") }
)
NavigationBarItem(
selected = selectedTab == 3,
onClick = { selectedTab = 3 },
icon = { Icon(Icons.Rounded.Settings, contentDescription = "System") },
label = { Text("System") }
)
}
}
) { innerPadding ->
when (selectedTab) {
0 -> DashboardTab(
modifier = Modifier.padding(innerPadding),
state = state,
onEnableFirewall = requestFirewallEnable,
onStopFirewall = { viewModel.stopFirewall() },
onStartWorkProfile = {
runCatching {
provisionLauncher.launch(WorkProfileController.buildProvisionIntent(context))
}.onFailure {
viewModel.setBanner("Provisioning unavailable on this device: ${it.message}")
}
},
onOpenPlayStore = {
if (!WorkProfileController.openPlayStore(context)) {
viewModel.setBanner("Google Play Store is not installed inside this profile.")
}
},
onOpenSettings = { WorkProfileController.openWorkSettings(context) },
onGoToNetwork = { selectedTab = 1 },
onGoToVm = { selectedTab = 2 }
)
1 -> NetworkTab(
modifier = Modifier.padding(innerPadding),
state = state,
onToggleWifi = { viewModel.toggleVirtualWifi(it) },
onToggleData = { viewModel.toggleVirtualMobileData(it) },
onToggleStrict = { viewModel.toggleStrictKillSwitch(it) },
onEnableFirewall = requestFirewallEnable,
onStopFirewall = { viewModel.stopFirewall() },
onToggleGateway = { viewModel.toggleGateway(it) },
onSearchChange = { viewModel.setSearchQuery(it) },
onShowSystemChange = { viewModel.setShowSystemApps(it) },
onToggleApp = { pkg, allow ->
viewModel.toggleAppInternet(pkg, allow)
if (!viewModel.isVpnPrepared()) requestFirewallEnable()
}
)
2 -> StorageVmTab(
modifier = Modifier.padding(innerPadding),
state = state,
onClearCache = { viewModel.clearCacheOnly() },
onExportBackup = { exportBackupLauncher.launch("droiddual_backup.zip") },
onRestoreBackup = { restoreBackupLauncher.launch(arrayOf("application/zip", "*/*")) },
onCreateSparseDisk = { mb -> viewModel.createSparseDisk(mb) },
onImportImage = { importImageLauncher.launch(arrayOf("*/*")) },
onSelectImage = { viewModel.selectGuestImage(it) },
onDeleteImage = { viewModel.deleteGuestImage(it) },
onUpdateVmConfig = { v, r, res -> viewModel.updateVmConfig(v, r, res) },
onStartVm = { viewModel.startVmEngine() },
onStopVm = { viewModel.stopVmEngine() },
onCopyAdb = { cmd -> copyToClipboard(context, cmd); viewModel.setBanner("ADB command copied.") }
)
3 -> SystemTab(
modifier = Modifier.padding(innerPadding),
state = state
)
}
}
}

@Composable
private fun DashboardTab(
modifier: Modifier,
state: UiState,
onEnableFirewall: () -> Unit,
onStopFirewall: () -> Unit,
onStartWorkProfile: () -> Unit,
onOpenPlayStore: () -> Unit,
onOpenSettings: () -> Unit,
onGoToNetwork: () -> Unit,
onGoToVm: () -> Unit
) {
val caps = state.caps
LazyColumn(
modifier = modifier
.fillMaxSize()
.padding(horizontal = 14.dp),
verticalArrangement = Arrangement.spacedBy(12.dp)
) {
item { Spacer(Modifier.height(4.dp)) }

item {
Card(
colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant),
shape = RoundedCornerShape(16.dp)
) {
Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
Row(verticalAlignment = Alignment.CenterVertically) {
Icon(
if (caps?.isRunningInManagedProfile == true) Icons.Rounded.CheckCircle else Icons.Rounded.PhoneAndroid,
contentDescription = null,
tint = if (caps?.isRunningInManagedProfile == true) MaterialTheme.colorScheme.secondary else MaterialTheme.colorScheme.primary
)
Spacer(Modifier.width(8.dp))
Text(
text = caps?.recommendedEngine ?: "Probing hardware...",
style = MaterialTheme.typography.titleMedium,
fontWeight = FontWeight.SemiBold
)
}
Text(
text = if (caps?.isRunningInManagedProfile == true) {
"Isolated Android environment is active. Apps installed here keep separate storage, Google Play Store sign-in, and Widevine DRM playback for PW lectures."
} else {
"For Play Store & DRM-protected video lectures (like Physics Wallah), create an Isolated Work Profile below, then install DroidDual VM inside it to control its Virtual Wi-Fi & per-app firewall without affecting your main phone."
},
style = MaterialTheme.typography.bodySmall,
color = MaterialTheme.colorScheme.onSurfaceVariant
)
Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
if (caps?.isRunningInManagedProfile == true) {
Button(onClick = onOpenPlayStore, modifier = Modifier.weight(1f)) {
Icon(Icons.Rounded.Apps, null, Modifier.size(18.dp))
Spacer(Modifier.width(6.dp))
Text("Play Store")
}
OutlinedButton(onClick = onOpenSettings, modifier = Modifier.weight(1f)) {
Icon(Icons.Rounded.Settings, null, Modifier.size(18.dp))
Spacer(Modifier.width(6.dp))
Text("Settings")
}
} else {
Button(
onClick = onStartWorkProfile,
enabled = caps?.canProvisionManagedProfile == true,
modifier = Modifier.weight(1f)
) {
Icon(Icons.Rounded.Shield, null, Modifier.size(18.dp))
Spacer(Modifier.width(6.dp))
Text("Create Isolated Space")
}
OutlinedButton(onClick = onGoToVm) {
Text("VM Disk")
}
}
}
if (caps != null && !caps.isRunningInManagedProfile && !caps.canProvisionManagedProfile) {
Text(
"Work Profile provisioning reported unavailable (another Work Profile may already exist on this phone, or OEM policy blocks it).",
style = MaterialTheme.typography.labelSmall,
color = MaterialTheme.colorScheme.tertiary
)
}
}
}
}

item {
Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
MetricCard(
modifier = Modifier.weight(1f),
icon = Icons.Rounded.Memory,
title = "Host RAM",
value = if (caps != null) "${caps.availableRamMb} / ${caps.totalRamMb} MB" else "...",
subtitle = caps?.allocation?.tier?.label ?: "Detecting"
)
MetricCard(
modifier = Modifier.weight(1f),
icon = Icons.Rounded.Thermostat,
title = "Thermal",
value = state.thermal.statusLabel,
subtitle = state.thermal.maxCpuTempC?.let { "%.1f °C".format(it) } ?: "Sensor restricted"
)
}
}

item {
Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
MetricCard(
modifier = Modifier.weight(1f),
icon = if (state.effectiveNetState == EffectiveNetState.AVAILABLE) Icons.Rounded.Wifi else Icons.Rounded.WifiOff,
title = "Virtual Net",
value = state.effectiveNetState.label,
subtitle = if (state.firewall.tunnelActive) "VPN kill-switch ON" else "Firewall standby"
)
MetricCard(
modifier = Modifier.weight(1f),
icon = Icons.Rounded.Storage,
title = "Isolated Disk",
value = formatBytes(state.storage.imagesBytes + state.storage.dataBytes),
subtitle = "Cache: ${formatBytes(state.storage.cacheBytes)}"
)
}
}

item {
Card(shape = RoundedCornerShape(16.dp)) {
Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
Text("Firewall & Runtime Controls", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
Button(onClick = onEnableFirewall, modifier = Modifier.weight(1f)) {
Icon(Icons.Rounded.PlayArrow, null, Modifier.size(18.dp))
Spacer(Modifier.width(4.dp))
Text("Start Firewall")
}
OutlinedButton(
onClick = onStopFirewall,
modifier = Modifier.weight(1f),
colors = ButtonDefaults.outlinedButtonColors(contentColor = MaterialTheme.colorScheme.error)
) {
Icon(Icons.Rounded.Stop, null, Modifier.size(18.dp))
Spacer(Modifier.width(4.dp))
Text("Stop Firewall")
}
}
Row(
Modifier.fillMaxWidth(),
horizontalArrangement = Arrangement.SpaceBetween,
verticalAlignment = Alignment.CenterVertically
) {
Text(
"Blocked: ${state.firewall.blockedPackets} pkts (${formatBytes(state.firewall.blockedBytes)})",
style = MaterialTheme.typography.bodySmall,
color = MaterialTheme.colorScheme.onSurfaceVariant
)
TextButton(onClick = onGoToNetwork) { Text("App Rules") }
}
}
}
}

if (caps != null && caps.feasibilityNotes.isNotEmpty()) {
item {
Card(shape = RoundedCornerShape(16.dp)) {
Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
Row(verticalAlignment = Alignment.CenterVertically) {
Icon(Icons.Rounded.Info, null, tint = MaterialTheme.colorScheme.primary)
Spacer(Modifier.width(8.dp))
Text("Device Feasibility Notes", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
}
caps.feasibilityNotes.forEach { note ->
Text("• $note", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
}
}
}
}
}

item { Spacer(Modifier.height(12.dp)) }
}
}

@Composable
private fun NetworkTab(
modifier: Modifier,
state: UiState,
onToggleWifi: (Boolean) -> Unit,
onToggleData: (Boolean) -> Unit,
onToggleStrict: (Boolean) -> Unit,
onEnableFirewall: () -> Unit,
onStopFirewall: () -> Unit,
onToggleGateway: (Boolean) -> Unit,
onSearchChange: (String) -> Unit,
onShowSystemChange: (Boolean) -> Unit,
onToggleApp: (String, Boolean) -> Unit
) {
val filteredApps = remember(state.apps, state.searchQuery) {
val q = state.searchQuery.trim().lowercase()
if (q.isEmpty()) state.apps
else state.apps.filter { it.label.lowercase().contains(q) || it.packageName.lowercase().contains(q) }
}

LazyColumn(
modifier = modifier
.fillMaxSize()
.padding(horizontal = 14.dp),
verticalArrangement = Arrangement.spacedBy(10.dp)
) {
item { Spacer(Modifier.height(4.dp)) }

item {
Card(
colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant),
shape = RoundedCornerShape(16.dp)
) {
Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
Text("Independent Virtual Network Toggles", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
Text(
"Host: ${if (state.hostHasWifi) "Wi-Fi" else if (state.hostHasCellular) "Cellular" else "Offline"}",
style = MaterialTheme.typography.bodySmall
)
Text(
"Virtual: ${state.effectiveNetState.label}",
style = MaterialTheme.typography.bodySmall,
fontWeight = FontWeight.Bold,
color = if (state.effectiveNetState == EffectiveNetState.AVAILABLE) {
MaterialTheme.colorScheme.secondary
} else {
MaterialTheme.colorScheme.error
}
)
}

SwitchRow(
icon = if (state.virtualWifiEnabled) Icons.Rounded.Wifi else Icons.Rounded.WifiOff,
title = "Virtual Wi-Fi",
subtitle = "Blocks all virtual traffic when OFF in strict mode.",
checked = state.virtualWifiEnabled,
onCheckedChange = onToggleWifi
)
SwitchRow(
icon = if (state.virtualMobileDataEnabled) Icons.Rounded.SignalCellularAlt else Icons.Rounded.SignalCellularOff,
title = "Virtual Mobile Data",
subtitle = "Prevents virtual apps using host cellular connection when OFF.",
checked = state.virtualMobileDataEnabled,
onCheckedChange = onToggleData
)
SwitchRow(
icon = Icons.Rounded.Security,
title = "Strict Wi-Fi Kill-Switch",
subtitle = "Enforces exact Host x Virtual Wi-Fi truth table (default ON).",
checked = state.strictWifiKillSwitch,
onCheckedChange = onToggleStrict
)

Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
Button(onClick = onEnableFirewall, modifier = Modifier.weight(1f)) {
Text(if (state.firewall.tunnelActive) "Re-Apply VPN" else "Activate VPN Firewall")
}
if (state.firewall.tunnelActive) {
OutlinedButton(onClick = onStopFirewall) { Text("Stop") }
}
}

state.firewall.lastError?.let { err ->
Text(err, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.error)
}
}
}
}

item {
Card(shape = RoundedCornerShape(16.dp)) {
Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
Row(
Modifier.fillMaxWidth(),
horizontalArrangement = Arrangement.SpaceBetween,
verticalAlignment = Alignment.CenterVertically
) {
Column(Modifier.weight(1f)) {
Text("Local VM Proxy Gateway", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
Text(
"127.0.0.1:${state.gateway.port} • ${state.gateway.activeConnections} active • TX ${formatBytes(state.gateway.txBytes)} / RX ${formatBytes(state.gateway.rxBytes)}",
style = MaterialTheme.typography.labelSmall,
color = MaterialTheme.colorScheme.onSurfaceVariant
)
}
Switch(checked = state.gateway.running, onCheckedChange = onToggleGateway)
}
state.gateway.lastError?.let {
Text(it, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.error)
}
}
}
}

item {
Card(shape = RoundedCornerShape(16.dp)) {
Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
Text(
"Per-App Internet Access (${state.blockedPackages.size} blocked)",
style = MaterialTheme.typography.titleSmall,
fontWeight = FontWeight.SemiBold
)
OutlinedTextField(
value = state.searchQuery,
onValueChange = onSearchChange,
modifier = Modifier.fillMaxWidth(),
singleLine = true,
leadingIcon = { Icon(Icons.Rounded.Search, null) },
placeholder = { Text("Search PW, YouTube, Chrome, Telegram...") }
)
Row(
Modifier.fillMaxWidth(),
horizontalArrangement = Arrangement.SpaceBetween,
verticalAlignment = Alignment.CenterVertically
) {
Text("Show system apps", style = MaterialTheme.typography.bodySmall)
Switch(checked = state.showSystemApps, onCheckedChange = onShowSystemChange)
}
}
}
}

if (state.appsLoading) {
item {
Row(Modifier.fillMaxWidth().padding(16.dp), horizontalArrangement = Arrangement.Center) {
CircularProgressIndicator(Modifier.size(24.dp))
}
}
} else {
items(filteredApps, key = { it.packageName }) { app ->
AppNetRow(
app = app,
allowed = !state.blockedPackages.contains(app.packageName),
onToggle = { allow -> onToggleApp(app.packageName, allow) }
)
}
}

item { Spacer(Modifier.height(12.dp)) }
}
}

@Composable
private fun StorageVmTab(
modifier: Modifier,
state: UiState,
onClearCache: () -> Unit,
onExportBackup: () -> Unit,
onRestoreBackup: () -> Unit,
onCreateSparseDisk: (Long) -> Unit,
onImportImage: () -> Unit,
onSelectImage: (String) -> Unit,
onDeleteImage: (String) -> Unit,
onUpdateVmConfig: (Int, Int, String) -> Unit,
onStartVm: () -> Unit,
onStopVm: () -> Unit,
onCopyAdb: (String) -> Unit
) {
val storage = state.storage
val caps = state.caps
val pre = state.preflight

LazyColumn(
modifier = modifier
.fillMaxSize()
.padding(horizontal = 14.dp),
verticalArrangement = Arrangement.spacedBy(12.dp)
) {
item { Spacer(Modifier.height(4.dp)) }

item {
Card(shape = RoundedCornerShape(16.dp)) {
Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
Text("Persistent Isolated Storage", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
val usedRatio = if (storage.hostTotalBytes > 0L) {
((storage.hostTotalBytes - storage.hostFreeBytes).toFloat() / storage.hostTotalBytes.toFloat()).coerceIn(0f, 1f)
} else 0f
LinearProgressIndicator(progress = { usedRatio }, modifier = Modifier.fillMaxWidth())
Text(
"Host Free: ${formatBytes(storage.hostFreeBytes)} / ${formatBytes(storage.hostTotalBytes)}",
style = MaterialTheme.typography.bodySmall
)
Text(
"Images: ${formatBytes(storage.imagesBytes)} • Data: ${formatBytes(storage.dataBytes)} • Cache: ${formatBytes(storage.cacheBytes)}",
style = MaterialTheme.typography.labelSmall,
color = MaterialTheme.colorScheme.onSurfaceVariant
)
Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
OutlinedButton(onClick = onClearCache, modifier = Modifier.weight(1f)) {
Icon(Icons.Rounded.DeleteSweep, null, Modifier.size(16.dp))
Spacer(Modifier.width(4.dp))
Text("Clear Cache")
}
OutlinedButton(onClick = onExportBackup, modifier = Modifier.weight(1f)) {
Icon(Icons.Rounded.Backup, null, Modifier.size(16.dp))
Spacer(Modifier.width(4.dp))
Text("Backup")
}
OutlinedButton(onClick = onRestoreBackup) {
Icon(Icons.Rounded.Restore, null, Modifier.size(16.dp))
}
}
}
}
}

item {
Card(shape = RoundedCornerShape(16.dp)) {
Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
Text("Guest Disk Images", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
Button(onClick = onImportImage, modifier = Modifier.weight(1f)) {
Icon(Icons.Rounded.FolderOpen, null, Modifier.size(16.dp))
Spacer(Modifier.width(6.dp))
Text("Import .img/.qcow2")
}
OutlinedButton(onClick = { onCreateSparseDisk(2048L) }) {
Icon(Icons.Rounded.Add, null, Modifier.size(16.dp))
Spacer(Modifier.width(4.dp))
Text("2 GB Sparse")
}
}
if (storage.images.isEmpty()) {
Text(
"No guest images yet. Create a sparse disk or legally import a custom AOSP/Linux image.",
style = MaterialTheme.typography.bodySmall,
color = MaterialTheme.colorScheme.onSurfaceVariant
)
} else {
storage.images.forEach { img ->
Row(
Modifier
.fillMaxWidth()
.clip(RoundedCornerShape(10.dp))
.background(
if (img.name == state.selectedGuestImage) MaterialTheme.colorScheme.surfaceVariant
else Color.Transparent
)
.padding(horizontal = 8.dp, vertical = 4.dp),
verticalAlignment = Alignment.CenterVertically
) {
Column(Modifier.weight(1f)) {
Text(img.name, style = MaterialTheme.typography.bodyMedium, maxLines = 1, overflow = TextOverflow.Ellipsis)
Text("Logical size: ${formatBytes(img.sizeBytes)}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
}
TextButton(onClick = { onSelectImage(img.name) }) {
Text(if (img.name == state.selectedGuestImage) "Selected" else "Select")
}
IconButton(onClick = { onDeleteImage(img.name) }) {
Icon(Icons.Rounded.Delete, contentDescription = "Delete", tint = MaterialTheme.colorScheme.error)
}
}
}
}
}
}
}

if (caps != null) {
item {
val maxVcpus = caps.allocation.safeMaxVcpus.coerceAtLeast(1)
val maxRam = caps.allocation.safeMaxRamMb.coerceAtLeast(256)
Card(shape = RoundedCornerShape(16.dp)) {
Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
Text("Adaptive Resource Allocation (${caps.allocation.tier.label})", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
Text("vCPUs: ${state.vmVcpus} (safe max $maxVcpus)", style = MaterialTheme.typography.bodySmall)
Slider(
value = state.vmVcpus.toFloat().coerceIn(1f, maxVcpus.toFloat()),
onValueChange = { onUpdateVmConfig(it.roundToInt(), state.vmRamMb, state.vmResolution) },
valueRange = 1f..maxVcpus.toFloat(),
enabled = maxVcpus > 1
)
Text("Guest RAM: ${state.vmRamMb} MB (safe max $maxRam MB)", style = MaterialTheme.typography.bodySmall)
Slider(
value = state.vmRamMb.toFloat().coerceIn(256f, maxRam.toFloat()),
onValueChange = { onUpdateVmConfig(state.vmVcpus, it.roundToInt(), state.vmResolution) },
valueRange = 256f..maxRam.toFloat(),
enabled = maxRam > 256
)
}
}
}
}

if (pre != null) {
item {
Card(
colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant),
shape = RoundedCornerShape(16.dp)
) {
Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
Row(verticalAlignment = Alignment.CenterVertically) {
Icon(Icons.Rounded.Terminal, null, tint = MaterialTheme.colorScheme.primary)
Spacer(Modifier.width(8.dp))
Text("VM Engine: ${state.vmRuntime.status.label}", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
}
pre.blockers.forEach { b ->
Row(verticalAlignment = Alignment.Top) {
Icon(Icons.Rounded.Warning, null, Modifier.size(16.dp), tint = MaterialTheme.colorScheme.tertiary)
Spacer(Modifier.width(6.dp))
Text(b, style = MaterialTheme.typography.bodySmall)
}
}
Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
Button(
onClick = onStartVm,
enabled = pre.canStartQemuNow && state.vmRuntime.status != VmRunState.RUNNING,
modifier = Modifier.weight(1f)
) {
Text("Start Guest VM")
}
OutlinedButton(
onClick = onStopVm,
enabled = state.vmRuntime.status == VmRunState.RUNNING || state.vmRuntime.status == VmRunState.STARTING
) {
Text("Stop")
}
}
Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
Text(
"AVF ADB grant command (Android 16/17 dev):",
style = MaterialTheme.typography.labelSmall,
modifier = Modifier.weight(1f)
)
IconButton(onClick = { onCopyAdb(pre.adbAvfGrantCommand) }) {
Icon(Icons.Rounded.ContentCopy, contentDescription = "Copy ADB command")
}
}
if (state.vmRuntime.consoleLines.isNotEmpty()) {
Column(
Modifier
.fillMaxWidth()
.clip(RoundedCornerShape(8.dp))
.background(Color(0xFF020617))
.padding(8.dp)
) {
state.vmRuntime.consoleLines.takeLast(12).forEach { ln ->
Text(ln, fontFamily = FontFamily.Monospace, fontSize = 11.sp, color = Color(0xFF86EFAC))
}
}
}
}
}
}
}

item { Spacer(Modifier.height(12.dp)) }
}
}

@Composable
private fun SystemTab(modifier: Modifier, state: UiState) {
val caps = state.caps
LazyColumn(
modifier = modifier
.fillMaxSize()
.padding(horizontal = 14.dp),
verticalArrangement = Arrangement.spacedBy(12.dp)
) {
item { Spacer(Modifier.height(4.dp)) }

if (caps != null) {
item {
Card(shape = RoundedCornerShape(16.dp)) {
Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
Text("Native Hardware & Hypervisor Probe", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
InfoLine("Device", "${caps.manufacturer} ${caps.model}")
InfoLine("Android", "${caps.androidVersion} (API ${caps.apiLevel})")
InfoLine("ABIs", caps.supportedAbis.joinToString(", "))
InfoLine("Kernel", caps.kernelRelease)
InfoLine("Page Size", "${caps.pageSizeBytes} bytes")
InfoLine("CPU Cores", "${caps.cpuCores}")
InfoLine("/dev/kvm", caps.kvmState.label)
InfoLine("/dev/gzvm", caps.gzvmState.label)
InfoLine("Hypervisor Prop", caps.hypervisorVersion.ifBlank { "none" })
InfoLine("AVF APEX", if (caps.hasAvfApex) "Installed" else "Not installed")
InfoLine("MANAGE_VM Perm", if (caps.hasManageVmPermission) "Granted" else "Not granted")
InfoLine("USE_CUSTOM_VM Perm", if (caps.hasCustomVmPermission) "Granted" else "Not granted")
InfoLine("Work Profile Feature", if (caps.supportsManagedProfiles) "Supported" else "Not supported")
}
}
}
}

item {
Card(
colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant),
shape = RoundedCornerShape(16.dp)
) {
Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
Row(verticalAlignment = Alignment.CenterVertically) {
Icon(Icons.Rounded.ErrorOutline, null, tint = MaterialTheme.colorScheme.tertiary)
Spacer(Modifier.width(8.dp))
Text("Google Play Store & DRM Honesty Notice", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
}
Text(
"• Proprietary Google Play Store and Google Play Services cannot legally be bundled inside a custom guest VM image without MADA licensing and CTS certification.\n" +
"• Physics Wallah (PW) and similar educational apps may use Widevine DRM and Play Integrity checks for offline video lectures. Uncertified or emulated Android VMs fail these checks.\n" +
"• Using Android's built-in Isolated Work Profile gives you genuine CTS-certified Play Store, separate storage, and hardware Widevine DRM at zero virtualization overhead.\n" +
"• If you run an open-source AOSP guest VM instead, use legal open-source app stores such as F-Droid.",
style = MaterialTheme.typography.bodySmall,
color = MaterialTheme.colorScheme.onSurfaceVariant
)
}
}
}

item { Spacer(Modifier.height(12.dp)) }
}
}

@Composable
private fun MetricCard(
modifier: Modifier,
icon: ImageVector,
title: String,
value: String,
subtitle: String
) {
Card(modifier = modifier, shape = RoundedCornerShape(14.dp)) {
Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
Row(verticalAlignment = Alignment.CenterVertically) {
Icon(icon, null, Modifier.size(16.dp), tint = MaterialTheme.colorScheme.primary)
Spacer(Modifier.width(6.dp))
Text(title, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
}
Text(value, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
Text(subtitle, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
}
}
}

@Composable
private fun SwitchRow(
icon: ImageVector,
title: String,
subtitle: String,
checked: Boolean,
onCheckedChange: (Boolean) -> Unit
) {
Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
Icon(icon, null, tint = if (checked) MaterialTheme.colorScheme.secondary else MaterialTheme.colorScheme.error)
Spacer(Modifier.width(10.dp))
Column(Modifier.weight(1f)) {
Text(title, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium)
Text(subtitle, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
}
Switch(checked = checked, onCheckedChange = onCheckedChange)
}
}

@Composable
private fun AppNetRow(
app: InstalledAppEntry,
allowed: Boolean,
onToggle: (Boolean) -> Unit
) {
Card(shape = RoundedCornerShape(12.dp)) {
Row(
Modifier
.fillMaxWidth()
.padding(horizontal = 12.dp, vertical = 10.dp),
verticalAlignment = Alignment.CenterVertically
) {
Column(Modifier.weight(1f)) {
Text(app.label, style = MaterialTheme.typography.bodyMedium, maxLines = 1, overflow = TextOverflow.Ellipsis)
Text(
"${app.packageName} • ${if (allowed) "Internet ON" else "BLOCKED"}",
style = MaterialTheme.typography.labelSmall,
color = if (allowed) MaterialTheme.colorScheme.onSurfaceVariant else MaterialTheme.colorScheme.error,
maxLines = 1,
overflow = TextOverflow.Ellipsis
)
}
Switch(checked = allowed, onCheckedChange = onToggle)
}
}
}

@Composable
private fun InfoLine(label: String, value: String) {
Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
Text(label, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
Spacer(Modifier.width(12.dp))
Text(value, style = MaterialTheme.typography.bodySmall, fontWeight = FontWeight.Medium)
}
HorizontalDivider(color = MaterialTheme.colorScheme.surfaceVariant)
}

private fun copyToClipboard(context: Context, text: String) {
val cm = context.getSystemService(ClipboardManager::class.java) ?: return
cm.setPrimaryClip(ClipData.newPlainText("ADB Command", text))
}
""")

write_file("app/src/main/kotlin/com/droiddual/vm/MainActivity.kt", r"""
package com.droiddual.vm

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import com.droiddual.vm.ui.DroidDualAppScreen
import com.droiddual.vm.ui.MainViewModel
import com.droiddual.vm.ui.theme.DroidDualTheme

class MainActivity : ComponentActivity() {
private val viewModel: MainViewModel by viewModels()

override fun onCreate(savedInstanceState: Bundle?) {
super.onCreate(savedInstanceState)
enableEdgeToEdge()
setContent {
DroidDualTheme {
DroidDualAppScreen(viewModel = viewModel)
}
}
}
}
""")

write_file("app/src/test/kotlin/com/droiddual/vm/NetworkPolicyEngineTest.kt", r"""
package com.droiddual.vm

import com.droiddual.vm.core.EffectiveNetState
import com.droiddual.vm.core.NetworkPolicyEngine
import com.droiddual.vm.core.NetworkPolicyInput
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class NetworkPolicyEngineTest {

@Test
fun hostOn_virtualWifiOn_isAvailableWithPerAppBlocks() {
val blocked = setOf("in.physicswallah.app", "com.android.chrome")
val d = NetworkPolicyEngine.evaluate(
NetworkPolicyInput(
hostHasWifi = true,
hostHasCellular = false,
hostHasOtherValidated = false,
virtualWifiEnabled = true,
virtualMobileDataEnabled = true,
strictWifiKillSwitch = true,
blockedPackages = blocked
)
)
assertEquals(EffectiveNetState.AVAILABLE, d.state)
assertFalse(d.blockAllApps)
assertEquals(blocked, d.packagesToSinkhole)
}

@Test
fun hostOn_virtualWifiOff_strictBlocksAll() {
val d = NetworkPolicyEngine.evaluate(
NetworkPolicyInput(
hostHasWifi = false,
hostHasCellular = true,
hostHasOtherValidated = false,
virtualWifiEnabled = false,
virtualMobileDataEnabled = true,
strictWifiKillSwitch = true,
blockedPackages = setOf("in.physicswallah.app")
)
)
assertEquals(EffectiveNetState.BLOCKED_VIRTUAL_WIFI_OFF, d.state)
assertTrue(d.blockAllApps)
}

@Test
fun hostOffline_virtualWifiOn_isUnavailable() {
val d = NetworkPolicyEngine.evaluate(
NetworkPolicyInput(
hostHasWifi = false,
hostHasCellular = false,
hostHasOtherValidated = false,
virtualWifiEnabled = true,
virtualMobileDataEnabled = true,
strictWifiKillSwitch = true,
blockedPackages = emptySet()
)
)
assertEquals(EffectiveNetState.UNAVAILABLE_HOST_OFFLINE, d.state)
assertFalse(d.blockAllApps)
}

@Test
fun hostOffline_virtualWifiOff_staysBlockedToPreventReconnectLeak() {
val d = NetworkPolicyEngine.evaluate(
NetworkPolicyInput(
hostHasWifi = false,
hostHasCellular = false,
hostHasOtherValidated = false,
virtualWifiEnabled = false,
virtualMobileDataEnabled = false,
strictWifiKillSwitch = true,
blockedPackages = emptySet()
)
)
assertEquals(EffectiveNetState.BLOCKED_BOTH_OFF, d.state)
assertTrue(d.blockAllApps)
}

@Test
fun hostCellular_virtualDataOff_blocksCellularBypass() {
val d = NetworkPolicyEngine.evaluate(
NetworkPolicyInput(
hostHasWifi = false,
hostHasCellular = true,
hostHasOtherValidated = false,
virtualWifiEnabled = true,
virtualMobileDataEnabled = false,
strictWifiKillSwitch = true,
blockedPackages = emptySet()
)
)
assertEquals(EffectiveNetState.BLOCKED_VIRTUAL_DATA_OFF, d.state)
assertTrue(d.blockAllApps)
}
}
""")

write_file("app/src/test/kotlin/com/droiddual/vm/PacketResponderTest.kt", r"""
package com.droiddual.vm

import com.droiddual.vm.net.PacketResponder
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class PacketResponderTest {

@Test
fun ipv4TcpSyn_producesValidRstAck() {
val pkt = ByteArray(40)
pkt[0] = 0x45.toByte()
PacketResponder.writeU16(pkt, 2, 40)
pkt[9] = 6.toByte()
pkt[12] = 198.toByte(); pkt[13] = 18; pkt[14] = 0; pkt[15] = 1
pkt[16] = 93; pkt[17] = 184.toByte(); pkt[18] = 216.toByte(); pkt[19] = 34
PacketResponder.writeU16(pkt, 20, 50000)
PacketResponder.writeU16(pkt, 22, 443)
PacketResponder.writeU32(pkt, 24, 1000L)
pkt[32] = 0x50.toByte()
pkt[33] = 0x02.toByte()

val out = ByteArray(1500)
val len = PacketResponder.buildRejection(pkt, pkt.size, out)
assertEquals(40, len)
assertEquals(443, PacketResponder.readU16(out, 20))
assertEquals(50000, PacketResponder.readU16(out, 22))
assertEquals(0x14, out[33].toInt() and 0xFF)
assertEquals(1001L, PacketResponder.readU32(out, 28))
assertEquals(0, PacketResponder.internetChecksum(out, 0, 20))
}

@Test
fun ipv4TcpRst_isIgnoredToPreventStorms() {
val pkt = ByteArray(40)
pkt[0] = 0x45.toByte()
PacketResponder.writeU16(pkt, 2, 40)
pkt[9] = 6.toByte()
pkt[32] = 0x50.toByte()
pkt[33] = 0x04.toByte()

val out = ByteArray(1500)
assertEquals(0, PacketResponder.buildRejection(pkt, pkt.size, out))
}

@Test
fun ipv4UdpDns_producesIcmpPortUnreachable() {
val pkt = ByteArray(36)
pkt[0] = 0x45.toByte()
PacketResponder.writeU16(pkt, 2, 36)
pkt[9] = 17.toByte()
pkt[12] = 198.toByte(); pkt[13] = 18; pkt[14] = 0; pkt[15] = 1
pkt[16] = 192.toByte(); pkt[17] = 0; pkt[18] = 2; pkt[19] = 1

val out = ByteArray(1500)
val len = PacketResponder.buildRejection(pkt, pkt.size, out)
assertTrue(len >= 48)
assertEquals(1, out[9].toInt() and 0xFF)
assertEquals(3, out[20].toInt() and 0xFF)
assertEquals(3, out[21].toInt() and 0xFF)
assertEquals(0, PacketResponder.internetChecksum(out, 20, len - 20))
}

@Test
fun ipv6TcpSyn_producesValidRstAck() {
val pkt = ByteArray(60)
pkt[0] = 0x60.toByte()
PacketResponder.writeU16(pkt, 4, 20)
pkt[6] = 6.toByte()
pkt[8] = 0xFD.toByte(); pkt[23] = 0x01
pkt[24] = 0x20; pkt[25] = 0x01; pkt[39] = 0x02
PacketResponder.writeU16(pkt, 40, 44444)
PacketResponder.writeU16(pkt, 42, 443)
PacketResponder.writeU32(pkt, 44, 55L)
pkt[52] = 0x50.toByte()
pkt[53] = 0x02.toByte()

val out = ByteArray(1500)
val len = PacketResponder.buildRejection(pkt, pkt.size, out)
assertEquals(60, len)
assertEquals(0x14, out[53].toInt() and 0xFF)
assertEquals(56L, PacketResponder.readU32(out, 48))
}

@Test
fun malformedPacket_returnsZeroSafely() {
val tiny = ByteArray(5)
val out = ByteArray(1500)
assertEquals(0, PacketResponder.buildRejection(tiny, tiny.size, out))
}
}
""")

write_file("app/src/test/kotlin/com/droiddual/vm/CapabilityModelsTest.kt", r"""
package com.droiddual.vm

import com.droiddual.vm.core.DeviceTier
import com.droiddual.vm.core.ResourceAllocator
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class CapabilityModelsTest {

@Test
fun lowRamDevice_usesLightweightCaps() {
val alloc = ResourceAllocator.compute(totalRamMb = 3072, cpuCores = 4)
assertEquals(DeviceTier.LOW, alloc.tier)
assertTrue(alloc.recommendedRamMb <= 1024)
assertTrue(alloc.safeMaxVcpus <= 2)
}

@Test
fun midRangeDevice_usesBalancedCaps() {
val alloc = ResourceAllocator.compute(totalRamMb = 6144, cpuCores = 8)
assertEquals(DeviceTier.BALANCED, alloc.tier)
assertTrue(alloc.recommendedRamMb <= 2048)
assertTrue(alloc.safeMaxVcpus in 2..4)
}

@Test
fun flagshipDevice_leavesHeadroomForHost() {
val alloc = ResourceAllocator.compute(totalRamMb = 12288, cpuCores = 8)
assertEquals(DeviceTier.PERFORMANCE, alloc.tier)
assertTrue(alloc.safeMaxRamMb <= (12288 * 0.45).toInt())
assertTrue(alloc.safeMaxVcpus <= 6)
}
}
""")

write_file("build-guest-image.sh", H + "!/usr/bin/env bash\n" + H + " Legal open-source guest image reference script (run on Linux x86_64/ARM64 build host).\n" + H + " IMPORTANT: Does NOT download or redistribute proprietary Google Play / GMS binaries.\nset -euo pipefail\n\n" + r"""echo "DroidDual VM: Legal Guest Image Preparation"
echo "Options:"
echo "  1) AOSP ARM64 (Cuttlefish / aosp_arm64): https://source.android.com/docs/setup/build/building"
echo "     Lunch target: aosp_cf_arm64_only_phone-trunk_staging-userdebug (or aosp_arm64)"
echo "     Artifacts: system.img, vendor.img, boot.img / Image"
echo "     Recommended FOSS app store inside AOSP guest: F-Droid (https://f-droid.org)"
echo ""
echo "  2) Lightweight Alpine ARM64 virt image (for AVF / QEMU testing without GUI):"
echo "     Download alpine-virt-aarch64 ISO + create sparse disk inside DroidDual VM."
echo ""
echo "  3) For official Google Play Store + Widevine DRM (Physics Wallah offline lectures):"
echo "     Use DroidDual VM's built-in Isolated Work Profile mode (zero virtualization penalty,"
echo "     CTS-certified Play Store, independent app data & VpnService firewall)."
""", executable=True)

write_file("README.md", H + " DroidDual VM\n\n" + r"""Dual-engine Android isolation & virtualization controller built with Kotlin, Jetpack Compose (Material 3), and a 16 KB page-size-ready C NDK hardware probe.

""" + H + H + " Modes\n" + r"""1. Isolated Work Profile Mode (Recommended for Play Store & Physics Wallah DRM): Genuine CTS-certified Android profile with separate storage and Google account, real VpnService sinkhole firewall with RFC-compliant TCP RST and ICMPv4/v6 Port Unreachable replies, and independent Virtual Wi-Fi, Virtual Mobile Data, strict kill-switch, and per-app internet toggles.
2. Local VM & Storage Engine Mode: Real persistent sparse disk creation, buffered SHA-256 image import, clear-cache-only, Zip-Slip-safe backup/restore, localhost-only (127.0.0.1:8118) HTTP/HTTPS-CONNECT gateway that immediately drops active sockets when virtual internet is disabled, and real hardware/AVF/KVM probe and QEMU process supervisor with honest W^X SELinux preflight checks.

""" + H + H + " Important Limitations\n" + r"""No proprietary Google Play Store / GMS APKs are redistributed.
Widevine DRM offline playback and Play Integrity fail on uncertified/emulated VMs.
Android 10+ enforces W^X rules blocking execve() of arbitrary binaries in writable app storage.
Direct /dev/kvm access is blocked on non-rooted consumer phones.
""")

print("\n[SUCCESS] DroidDualVM Android Studio project generated cleanly.")
