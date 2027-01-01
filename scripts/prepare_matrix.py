#!/usr/bin/env python3
"""v7.6: validate workflow_dispatch inputs -> matrix JSON.

Extracted from client-test.yml inline Python so it is unit-testable
locally (dry-run) and fails closed BEFORE any client job starts.
Two install formats, one run each (format input): mrpack and CF
zip are separate release cells -- 发几版验几版, 每种格式走自己的
安装路径; neither format's evidence stands in for the other.

- FORMAT must be "mrpack" or "cf" (default mrpack when unset, for
  local dry-runs; the workflow always passes it explicitly).
- URL must be present, contain "v7.6.13", AND its path must end
  with the suffix matching FORMAT (.mrpack for mrpack, -CF.zip
  for cf; query/fragment ignored). A CF zip URL pasted into an
  mrpack run (or vice versa) is rejected before any client
  starts, so a green run can never silently be the other format.
- sha256 must be a real 64-hex value, not a TODO placeholder, and
  not a known old-pack hash (KNOWN_OLD_SHA256, now incl. all six
  v7.6.7 mrpack+CF-zip hashes) -- for BOTH formats. The workflow
  sha defaults are still the v7.6.0 MRPACK hashes (client-test.yml
  not yet replaced), so a v7.6.13 run must override all three sha
  inputs via dispatch; a format=cf run
  must override all three with the CF-zip hashes (leaving an
  mrpack default in a cf run fails later at sha256sum -c, closed).
- cold_starts must be >= 3 (成品规矩) for variants=all and for
  skyblock/hardcore single runs, either format. SOLE exception:
  variants=normal with cold_starts=1 exactly is the Normal-only
  quick-verify path; it proves nothing about skyblock/hardcore
  and is NOT the all/3 release gate, and the exception does not
  widen with format. cold_starts=2, or 1 for all/skyblock/
  hardcore, still fails.

Env in: FORMAT, BOSS_ENTITY (optional), VARIANTS,
NORMAL_URL/SKYBLOCK_URL/HARDCORE_URL,
NORMAL_SHA/SKYBLOCK_SHA/HARDCORE_SHA, COLD_STARTS.
Stdout: one line "matrix={...}" for $GITHUB_OUTPUT. Exit 1 + ::error::
on any validation failure."""
import json, os, re, sys

PLACEHOLDER = "TODO_"
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
# Known v4.7.0 + v4.8.0 + v4.9.0 + v5.0.0 + v5.2.0 + v5.3.0 +
# v5.4.0 + v5.5.0 + v5.6.0 + v5.7.0 + v5.8.0 + v5.9.0 + v6.0.0 +
# v6.1.0 + v6.2.0 + v6.3.0 + v6.4.0 + v6.5.0 + v6.6.0 +
# v6.7.0 + v6.8.0 + v6.9.0 + v7.0.0 + v7.1.0 + v7.2.0 +
# v7.3.0 + v7.4.0 + v7.5.0 + v7.6.0 + v7.6.1 + v7.6.2 + v7.6.3 + v7.6.4 + v7.6.5 + v7.6.7 hashes (204 entries)
# (build_report_v470/v480/v490/
# v500/v520/v530/v540/v550/v560/v570/v580/v590/v600/v610/v620;
# v6.5.0 has TWO generations on record and BOTH are listed (12
# entries): the delivered files in goals/minecraft/files/
# (StarabyssChronicle-*-v6.5.0.mrpack / -CF.zip, sha256sum computed
# directly from those files, Normal 703f207d.../Skyblock
# 144c6d97.../Hardcore c5f2afff...) do NOT match
# v650-work/build_report_v650.json mrpack_sha256 (Normal
# cc92db0b.../Skyblock 02f63033.../Hardcore 7d3c433f..., which the
# v6.5 client-test.yml defaults also carried) -- either generation
# pasted here is the OLD pack. v6.3.0 + v6.4.0 hashes computed
# directly from the delivered files
# goals/minecraft/files/StarabyssChronicle-*-v6.3.0.mrpack and
# *-v6.3.0-CF.zip / *-v6.4.0.mrpack and *-v6.4.0-CF.zip (v6.4.0
# also matches build_report_v640.json); v5.0.0 + v5.3.0 + v5.4.0 +
# v5.5.0 + v5.6.0 + v5.7.0 + v5.8.0 + v5.9.0 + v6.0.0 + v6.1.0 +
# v6.2.0 + v6.3.0 + v6.4.0 + v6.5.0 (both generations) +
# v6.6.0 + v6.7.0 + v6.8.0 + v6.9.0 + v7.0.0 + v7.1.0 + v7.2.0 +
# v7.3.0 + v7.4.0 mrpack + CF zip,
# v5.2.0 mrpack x3).
# v6.9.0 is a single generation: delivered files
# goals/minecraft/files/StarabyssChronicle-*-v6.9.0.mrpack /
# -CF.zip sha256sum computed directly from those files
# (2026-12-23 line A; Normal mrpack 653ab1fa.../Skyblock
# fc8730b8.../Hardcore 4de6d293...) match
# v690-work/build_report_v690.json (mrpack_sha256 + cf_sha256)
# and the v6.9 client-test.yml defaults exactly -- no second
# generation to list. v6.8.0 is a single generation: delivered files
# goals/minecraft/files/StarabyssChronicle-*-v6.8.0.mrpack /
# -CF.zip sha256sum computed directly from those files
# (2026-12-23 line A; Normal mrpack 34a08b92.../Skyblock
# 12927d6b.../Hardcore 06e65c00...) match
# v680-work/build_report_v680.json (mrpack_sha256 + cf_sha256)
# and the v6.8 client-test.yml defaults exactly -- no second
# generation to list. v6.7.0 is a
# single generation: delivered files goals/minecraft/files/
# StarabyssChronicle-*-v6.7.0.mrpack / -CF.zip sha256sum computed
# directly from those files (2026-12-23 line A; Normal mrpack
# 3a5aa890.../Skyblock 9fbf530d.../Hardcore 4eed78b8...) match
# v670-work/build_report_v670.json (mrpack_sha256 + cf_sha256)
# and the v6.7 client-test.yml defaults exactly -- no second
# generation to list. v6.6.0 is also a single
# generation: delivered files goals/minecraft/files/
# StarabyssChronicle-*-v6.6.0.mrpack / -CF.zip sha256sum computed
# directly from those files (2026-12-23 line A; Normal mrpack
# 1b645b8f.../Skyblock 13b22aaf.../Hardcore feeda1b3...) match
# v660-work/build_report_v660.json and the v6.6 client-test.yml
# defaults exactly -- no second generation to list. v7.0.0 is a
# single generation: delivered files
# goals/minecraft/files/StarabyssChronicle-*-v7.0.0.mrpack /
# -CF.zip sha256sum computed directly from those files
# (2026-12-23 line A; Normal mrpack b56e6093.../Skyblock
# d16040ba.../Hardcore 0b4ec6bc...) match
# v700-work/build_report_v700.json (mrpack_sha256 + cf_sha256)
# and the v7.0 client-test.yml defaults exactly -- no second
# generation to list:
# v7.1.0 is a single generation: delivered files
# goals/minecraft/files/StarabyssChronicle-*-v7.1.0.mrpack /
# -CF.zip sha256sum computed directly from those files
# (2026-12-23 line A; Normal mrpack d30fc918.../Skyblock
# fb0c492b.../Hardcore 292dbf57...) match
# v710-work/build_report_v710.json (mrpack_sha256 + cf_sha256)
# and the v7.1 client-test.yml defaults exactly -- no second
# generation to list:
# v7.2.0 is a single generation: delivered files
# goals/minecraft/files/StarabyssChronicle-*-v7.2.0.mrpack /
# -CF.zip sha256sum computed directly from those files
# (2026-12-23 line A; Normal mrpack a8eeca1d.../Skyblock
# cea07c1d.../Hardcore 496e9453...) match
# v720-work/build_report_v720.json (mrpack_sha256 + cf_sha256)
# and the v7.2 client-test.yml defaults exactly -- no second
# generation to list:
# v7.3.0 is a single generation: delivered files
# goals/minecraft/files/StarabyssChronicle-*-v7.3.0.mrpack /
# -CF.zip sha256sum computed directly from those files
# (2026-12-23 line A; Normal mrpack 24bb7074.../Skyblock
# 97b64112.../Hardcore 2cce2ea9...) match
# v730-work/build_report_v730.json (mrpack_sha256 + cf_sha256)
# and the v7.3 client-test.yml defaults exactly -- no second
# generation to list:
# v7.4.0 is a single generation: delivered files
# goals/minecraft/files/StarabyssChronicle-*-v7.4.0.mrpack /
# -CF.zip sha256sum computed directly from those files
# (2026-12-23 line A; Normal mrpack 65a2f39b.../Skyblock
# aa03629a.../Hardcore b9aca1f2...) match
# v740-work/build_report_v740.json (mrpack_sha256 + cf_sha256)
# and the v7.4 client-test.yml defaults exactly -- no second
# generation to list:
# v7.5.0 is a single generation: delivered files
# goals/minecraft/files/StarabyssChronicle-*-v7.5.0.mrpack and
# *-v7.5.0-CF.zip sha256sum computed directly from those files
# (2026-12-24; Normal mrpack bdb24449.../Skyblock d0e6f775.../
# Hardcore 947f86da...; CF zip Normal 611cbfaf.../Skyblock
# 60013769.../Hardcore 4ff429ab...). Pasting one of these means
# testing the old pack -- reject by name, not just by URL, in
# case the asset was renamed.
KNOWN_OLD_SHA256 = {
    "4105444dd753279d83649080d1157065a2b6bb7c595f8a5a3cf8c6cf89a82329":
        "v4.7.0 Normal",
    "f1bffabfd9c36648908168a21fd2e302a537e9feda5deeae4a9cdd38c1348137":
        "v4.7.0 Skyblock",
    "e8dbfd7689ab4aa6bb8480a33c5a1ccbd8b8985cda0074432bd5437192dbce0c":
        "v4.7.0 Hardcore",
    "08577c42c288e914af3f82bce9b53e8728f6599db6fa200d6169fab1978ee238":
        "v4.8.0 Normal",
    "7d5100b8f7e961025a1516818faa623fbd7fcd855a444bdcd6cde5ac7778b6ba":
        "v4.8.0 Skyblock",
    "9632b2989485a35793447884413f19b34cafef5798363613efce56e4ff1f783a":
        "v4.8.0 Hardcore",
    "a8b2df12a28639c6d167cafaf05e27a12b9f3d8f86cb58ea94f11120e9c82b50":
        "v4.9.0 Normal",
    "3549020eb04cd349d49303d078d549b6efb63906707000b65aafe2be48ad2bd9":
        "v4.9.0 Skyblock",
    "cb9c09235e2a00ccf02cbe51ce0924da64026226d453b6995154cf467a94473d":
        "v4.9.0 Hardcore",
    "41e6d02aa73d2a3449bcd7af363cb27bd0ad6bcf6775a6cc107d5a6329dba162":
        "v5.0.0 Normal",
    "fcbb9ddea2423023f7239d467e3dc18ce736b3e3b4322c7b434bafb652fd225c":
        "v5.0.0 Skyblock",
    "6d06ccf2948ac6636270cf6d88ebdc9b2593bef46f23b6e264076d8e9e60be43":
        "v5.0.0 Hardcore",
    "ad740eed7aeac8b19cae5ee690039a97a60956188da28fa72918f286f0ec3253":
        "v5.0.0 Normal CF zip (not the mrpack)",
    "eb8ad1d46798fdcf2cbde6a8837f2f34ec42baf473501a6e0db9df1b7daea525":
        "v5.0.0 Skyblock CF zip (not the mrpack)",
    "a45597f3f864b78f1ac2e95d4eb2cbddbbda46de783a4e4624271515eb635f9d":
        "v5.0.0 Hardcore CF zip (not the mrpack)",
    "fa30e351d66534a074222ec64d5f6cdb53bbf7ceb4b974c517fc313784cf0e77":
        "v5.2.0 Normal",
    "0d71fb35d3261a3db2a6453c74ba2d88d719ea957c8caf487305770976090d5e":
        "v5.2.0 Skyblock",
    "d8bc6810120fd3ffcb88cf476e600061becd937733706f7f6e859dafdd9f66c8":
        "v5.2.0 Hardcore",
    "44f57d7ecff8d0d154ef97cdefd2244f23749fc7452df3d0a3a8820283ae93f2":
        "v5.3.0 Normal",
    "a85b462eafa1df6ac9fed2c15399834389abcf4b6fceee3da9291792b057c494":
        "v5.3.0 Skyblock",
    "68ca20e2365fd827ff8df38b77039cf191a3c58db554633a7994bc6076be0ca2":
        "v5.3.0 Hardcore",
    "e3d65f1dee925996fdec60aa01656e015f310e386feb394951d0864b9419fa62":
        "v5.3.0 Normal CF zip (not the mrpack)",
    "b2a474ba3de360f13ecc09cd95fcbdc76e38b4f021474d11151618bd29cf73b3":
        "v5.3.0 Skyblock CF zip (not the mrpack)",
    "969707ded1570b8dae233d8723413a39dd4472931b13011e3ea3101b0d4ea326":
        "v5.3.0 Hardcore CF zip (not the mrpack)",
    "4b1c004b78297c8fcaa2a3ca057c64ed7c65e2e14503f18e8f05cc2639fa0e47":
        "v5.4.0 Normal",
    "a23ac0c0161ee9f0af76c2d4c637f9589a6bdd8547677a31aad9d60e975242e1":
        "v5.4.0 Skyblock",
    "50b7746ed68bc4865024e3a6d845ea3b0caa0bfd78f304e79dd228e517d14c9a":
        "v5.4.0 Hardcore",
    "3ab1f78cdd0e84791dae9e31485cef480f628f38be4411a43b9e91b63228a324":
        "v5.4.0 Normal CF zip (not the mrpack)",
    "34e2e247fb0a0f8753e4a58ca76cbda5c9e42ef3cf3898bb2b76ff47d502b5af":
        "v5.4.0 Skyblock CF zip (not the mrpack)",
    "9a4933e3a4628b0e76a58d7d270de24bc641518368a9bc05b1a83c1d94a083c8":
        "v5.4.0 Hardcore CF zip (not the mrpack)",
    "a7ca8c0a5be1121ccfcf38e5785d65e1cdbc3a0eabac2a443f37d60d7a568b40":
        "v5.5.0 Normal",
    "475f53925a553cc4009c4f21aefb8dd6a9482a9b9d5dfcd12458476e4945b494":
        "v5.5.0 Skyblock",
    "d580d30b8a247384605066110ac8d7d411c8a93efa088d5432f9517eb8596323":
        "v5.5.0 Hardcore",
    "c69373e89e557b20c4d5f515e3569e6331e0288bd5c7d5f4af0e9da9693cb4c9":
        "v5.5.0 Normal CF zip (not the mrpack)",
    "699789bf8e1c428e64a6ac0d020e6d61f614dd5ee5cba03263b6c57104419cff":
        "v5.5.0 Skyblock CF zip (not the mrpack)",
    "925b408c041e0492e67fc874bd1144960e074b1a11bac623bfd6f63214c4fbe5":
        "v5.5.0 Hardcore CF zip (not the mrpack)",
    "d72e81945b2d4fbb80b8b9733bcae516493cf936d053d9d86831f8282d10c5db":
        "v5.6.0 Normal",
    "d48afeb37e7bd4fc33f3b63e66067bb69d8d7d58daf813c3cdfaa9c5073925b1":
        "v5.6.0 Skyblock",
    "5f8c5ac9a6d9b7301ed17f3f88fd2178a45d120300e8429a6d3f74227a1e655a":
        "v5.6.0 Hardcore",
    "0b77092572ac122b0d1dada38daa555adc5e00081854ba1d92b4602305ec5cff":
        "v5.6.0 Normal CF zip (not the mrpack)",
    "33a50ad0747ba141b6f58a9bd5d0b059ba6e85bbeecd7d49d5b1f59ff321f0cf":
        "v5.6.0 Skyblock CF zip (not the mrpack)",
    "6fb1af02247dc5beb60af8d4f015f5e65aa8a7827e5c78c5fd79d09e4bdd8336":
        "v5.6.0 Hardcore CF zip (not the mrpack)",
    "24585e4ad21ddfe71960906858d30a474dfd067117e1de6839cf5f643de3e7f4":
        "v5.7.0 Normal",
    "e0f00b9d862017bf326d7c15adb8eed4d53fda070a802e7d9bdaf313423f4407":
        "v5.7.0 Skyblock",
    "990fe5d4a00f437d8eaf612b77acb77e7ecdfe0c6eee51417284d083947bb504":
        "v5.7.0 Hardcore",
    "8c8e9f7132f03e67f96225cac6c8746fbcab623ce5dcfc6c86c1588e2bbd16af":
        "v5.7.0 Normal CF zip (not the mrpack)",
    "2ad8611d3a26391f8d1c707fb2be2d754542516808920e115db336f923e3b6f6":
        "v5.7.0 Skyblock CF zip (not the mrpack)",
    "cd6642ecd7d28472256808f71debae62c5d22861e4d9ee3b7df7742aca9ab2f0":
        "v5.7.0 Hardcore CF zip (not the mrpack)",
    "f722bb808f51579b981f60d74df1502771e795781cfaab5cc61c76372aa4e4a6":
        "v5.8.0 Normal",
    "82cb06caed3724c90b714dbd9c508f5db6154f05bfc27071205bd43601fa9538":
        "v5.8.0 Skyblock",
    "a5d4ed5ecdb8226badccd640ee05b48f4f04476e6dc6bf0401aef6de15b291ac":
        "v5.8.0 Hardcore",
    "b1acd49f0bc5cc4510192fd66b9b055a550918ff82e0502213c67329c7be5e26":
        "v5.8.0 Normal CF zip (not the mrpack)",
    "54122a406726ef2f1e47065f35659d823dcfc6a07e6489830dbb260a09601b69":
        "v5.8.0 Skyblock CF zip (not the mrpack)",
    "a04814238c02763b8a609f8d89202d5bd5fb6f64be4379b1ba7627f4fafa8217":
        "v5.8.0 Hardcore CF zip (not the mrpack)",
    "693663fdb9a27b581b2d27765e411348e037e653bafcd771029dbee1f55723cc":
        "v5.9.0 Normal",
    "878f45976853ab21e7fa9a29afd0cfced6751618a09e359da90082dadd10a54f":
        "v5.9.0 Skyblock",
    "12f13b552999359f73df54d9d32194ed6e71baeebce61e30c1998e8126bd7181":
        "v5.9.0 Hardcore",
    "4d62398f397c73c393f56602be4b9ae301dd80b673192055ee42ff3a52f77c1c":
        "v5.9.0 Normal CF zip (not the mrpack)",
    "a09bc187b2d797dedc7fae36d3c9565d1d11bdff6a8943c84d36a08693af5be1":
        "v5.9.0 Skyblock CF zip (not the mrpack)",
    "9f5ac5df015e14227550b78c9967856c33ca5373a2a860546c5d34f6a5be2bdd":
        "v5.9.0 Hardcore CF zip (not the mrpack)",
    "40a7ae7c60971dfd9068a12436c5111dc4567b34cfd7c89c08387d3f479c768f":
        "v6.0.0 Normal",
    "3081aa6f6c4f37a32d48f33156cc014f7d39177fab9aab31d19eb1c6b4e39a45":
        "v6.0.0 Skyblock",
    "08d19ba99d7f76db7bf9543d01328ab29d0edcfdfcbb9c61f48a29b90099fed9":
        "v6.0.0 Hardcore",
    "a85da364d42194f0088131fe8bd1bcbb19ba8c3ed79fea4c607036b4655e068c":
        "v6.0.0 Normal CF zip (not the mrpack)",
    "85ec71c0b70312558c8053f071e6adb2dc280ed97ba1f267fd10c862adef7510":
        "v6.0.0 Skyblock CF zip (not the mrpack)",
    "40d9b58e2f8f73f6033bb558b5e68eb719aa91dcf4f52c39af4ad650a3f5a189":
        "v6.0.0 Hardcore CF zip (not the mrpack)",
    "ae10270a6363540268471bcbe1e78e59f3908a6c4a25038fac7ec3ab8c247f66":
        "v6.1.0 Normal",
    "4e66bb723e218c08d76d9d07305932910ce16bd128a3926b9871de41587ffaac":
        "v6.1.0 Skyblock",
    "e9aa9a986081bdf2d3cdd40ec9be64d854bf3158c1a5db0054715963cdd9b896":
        "v6.1.0 Hardcore",
    "e2b421cf5cc227618f3c1a1bb7dd3c446667ff74471f993b09f84d2099d924f5":
        "v6.1.0 Normal CF zip (not the mrpack)",
    "9bc788559bf69351d4b817ad7420c332ee5b734a2b0dcbc769522b524bff6865":
        "v6.1.0 Skyblock CF zip (not the mrpack)",
    "6731d4c98407235211e9b1343cc8833a0dd529571eaa181f8c97548e77ce513b":
        "v6.1.0 Hardcore CF zip (not the mrpack)",
    "e286d196832f27dbaccde537177668521cc906749bc854ea18ee88ebdf874b13":
        "v6.2.0 Normal",
    "96c5b7effd7c16102827581a44176acc1922c126c0fcac3b50d6ea5eb4f06666":
        "v6.2.0 Skyblock",
    "1eb399484752433d7d67040404545019f583c7aab5d6a985cd80318a1a341d7a":
        "v6.2.0 Hardcore",
    "9094c6e9f8f7e5be89b5a1af778ab85715e60e97c388f35ac8c3e8766d7c56c4":
        "v6.2.0 Normal CF zip (not the mrpack)",
    "47e9c8e7440a0cc15a88b849c535546bec0511709d19ded6aa5f103e6e5ef5fe":
        "v6.2.0 Skyblock CF zip (not the mrpack)",
    "d5dde49d1f9307874eebea45a8d165ebc1f5a07c3ec2ade126c235aeaf0dce08":
        "v6.2.0 Hardcore CF zip (not the mrpack)",
    "f5eeb657dcc7609008195b851ce40b6ce6434d9faca27ff574cb0b8c536053be":
        "v6.3.0 Normal",
    "23352d6aa5dcb3c1417f21364ee8a2963510a082656b18ab7480c79902306b44":
        "v6.3.0 Skyblock",
    "37f6ce99b4a7b86bf895f4823416ae5bb8cbb7305f7f11fb5932e4beb1a8d68c":
        "v6.3.0 Hardcore",
    "5d5aee14aefd3903a6a776fddbd48972332f09a7e17c88f029c75a58a7326a25":
        "v6.3.0 Normal CF zip (not the mrpack)",
    "90204305512e4ca27bf187d74795b3fa3ba6404af1eecb26875fe66d0f0af419":
        "v6.3.0 Skyblock CF zip (not the mrpack)",
    "675b5ae88a8f46ced424061eebe99c1cb635a3a7fee9c24470cccba67a67ad69":
        "v6.3.0 Hardcore CF zip (not the mrpack)",
    "ea83e99fd69be1a53e9a520b42812738cce4c906d826c3f8e856576ddba85b5a":
        "v6.4.0 Normal",
    "1a83ad51a43f2bcacd78bc09c61ea453e666be62ba81d68f04aef64d1414c000":
        "v6.4.0 Skyblock",
    "06d6e93da92c8e0e4d16daa641902adf3cb8ba9aa903255aedf74ee995665129":
        "v6.4.0 Hardcore",
    "125aa70c6a2d13bd8b2fca72ed0fe9aa752d1cb25dd0d1d0bd911ee089ef3b68":
        "v6.4.0 Normal CF zip (not the mrpack)",
    "aafcead6d28948f3441361123ad2be39f0c303ff35d6f0966eaca8c0f728345c":
        "v6.4.0 Skyblock CF zip (not the mrpack)",
    "3c8b1cba9150ef8cfeb9a67cd4ca5973a0d9769ed9353f880ae2a18a2aca20b4":
        "v6.4.0 Hardcore CF zip (not the mrpack)",
    "703f207da8096b7a2c26271324e0be282929c93d10fb8e37bff032ec304cd2cb":
        "v6.5.0 Normal",
    "144c6d974996bc7a0bfda796904a5955660c94b3253a45bef4d3478c39cfd10c":
        "v6.5.0 Skyblock",
    "c5f2afff3fee4882c985f42f97fe8366804e1141b0e3b7ddfe64b0cc54be3d70":
        "v6.5.0 Hardcore",
    "29c0de3d7318832c111fd735242482e4faa4670e215c4a020e4d9865a8d7c7f8":
        "v6.5.0 Normal CF zip (not the mrpack)",
    "7a72df6289c77f21afff79c07708dcdf0596b1120c177c45da02212ad608e920":
        "v6.5.0 Skyblock CF zip (not the mrpack)",
    "c55536ea4104bf91abcc85c20b82c40a4b2730a3d8ee8013a8df39f6c0b79c0d":
        "v6.5.0 Hardcore CF zip (not the mrpack)",
    "cc92db0b35c5013bdde140774bb069b822ee27020959653dd2a83dceccad87ac":
        "v6.5.0 Normal (build-report/workflow-default generation)",
    "02f6303335ebe69d225b2fde8e81b7f0431c2f26f1d1b1ceea5387b1ef947bc2":
        "v6.5.0 Skyblock (build-report/workflow-default generation)",
    "7d3c433fea3e67f4ce60b95766471a4d012b769d601fdcba1eab93eeb14cd8dc":
        "v6.5.0 Hardcore (build-report/workflow-default generation)",
    "d96f5d86161cdfd14167fe2e686344a42b372c5fd6bf220a80e3af3487b6e4f6":
        "v6.5.0 Normal CF zip (build-report generation, not the mrpack)",
    "cb6bad29b459e02478b7a793a30e15ed323c9fdbb3457b0950ab17570b9e4236":
        "v6.5.0 Skyblock CF zip (build-report generation, not the mrpack)",
    "d02ba13567b47a02c8012837a44b5b375a4ca7b0d9be5710d3b6088975581086":
        "v6.5.0 Hardcore CF zip (build-report generation, not the mrpack)",
    "1b645b8f90527c447ca9d0ccc838d068d2e7d94ed2a5a40ece436791d0eb27bd":
        "v6.6.0 Normal",
    "13b22aafd78c461809a3be67cfc2fe1c5f47b9f98b290f6ce2b38b2418160014":
        "v6.6.0 Skyblock",
    "feeda1b31f0882ec44026c5afacceadefabbfab931f0298f4f357d10ef413614":
        "v6.6.0 Hardcore",
    "70449bdfacc6d91151ac12a42805f921a5f550b878859feff0130b0e9855b302":
        "v6.6.0 Normal CF zip (not the mrpack)",
    "52f8b4610de8c74cb8502c856882ab8019cf0a57522ee3612b0e9e53b59049f4":
        "v6.6.0 Skyblock CF zip (not the mrpack)",
    "b49fe6756d3617e1ac3be0ed1dc55f9e1b57e70fe584280d425371ec935d3746":
        "v6.6.0 Hardcore CF zip (not the mrpack)",
    "3a5aa890089c4383852eaa2515825bcade25799ba1b83c9ae9d097348daf3033":
        "v6.7.0 Normal",
    "9fbf530dec941a955368953dc27990b6944ba411c95af4a503716b20b8e92244":
        "v6.7.0 Skyblock",
    "4eed78b8df8e285ef3e00ce185361f28f981ddeb7a300244469a8af73ca655ca":
        "v6.7.0 Hardcore",
    "1640b602b23d8c6c5a19bbac0e8b14a4c61361089ab4c8dc5879029079e29d11":
        "v6.7.0 Normal CF zip (not the mrpack)",
    "a69c08f7ce14b505133eb8cb266469e9fba913dc8384dff69686bba91e568f48":
        "v6.7.0 Skyblock CF zip (not the mrpack)",
    "24db6762182e297581654ca5b842b9340f6dc6ecb9792c1b8d9c6b6dd3ed8c2b":
        "v6.7.0 Hardcore CF zip (not the mrpack)",
    "34a08b9298aed66e1c7c51358bb016cdaeba3030a616a1001bfc5c2e341c7094":
        "v6.8.0 Normal",
    "12927d6b7d4df6cd731be7c88ef3fbb659af8fa6a29b9255e37a66ac39420047":
        "v6.8.0 Skyblock",
    "06e65c00e3da98375115c88a1090a0a30d04fe042f1c52243e2eb1f7c8a0fc59":
        "v6.8.0 Hardcore",
    "0b9be135ead6944ef820c5b400c97b4a2561adc60c4d3398861419d6db95c456":
        "v6.8.0 Normal CF zip (not the mrpack)",
    "8cab4e6ab5ecd6786dd4e1d501ff17f69b626bd076f30873f8b42afdb81a1ba8":
        "v6.8.0 Skyblock CF zip (not the mrpack)",
    "b1196e28a518f889d3865c943f80c00627b6a726abed0bd0c33d93fcbb266c80":
        "v6.8.0 Hardcore CF zip (not the mrpack)",
    "653ab1fa6c7079bcabef79b894b7db2600e229dfd139132ec9300a3b1463c847":
        "v6.9.0 Normal",
    "fc8730b8482894e97cbfffa82d18f62242ccfea845e52e1b89d82bffb6901cb6":
        "v6.9.0 Skyblock",
    "4de6d2939e93f32f674d225b10032d16bbefe0e4938a6a8c6012c93badf89308":
        "v6.9.0 Hardcore",
    "8d4160205adf72809cb72f7281855d90f21f5e3941a0dac99387a522b33fe672":
        "v6.9.0 Normal CF zip (not the mrpack)",
    "35df3ed75e1d5356e02a116d0c16db77c386cae06f422d15deca4b79411bd44c":
        "v6.9.0 Skyblock CF zip (not the mrpack)",
    "609191e032d72445b829a4acfb928eb98ed21b9aff3a5e29c175c2f65b910a0c":
        "v6.9.0 Hardcore CF zip (not the mrpack)",
    "b56e6093081b95047d0d051a75c10de9702d1f7cbcd65b54c02a5399661f0130":
        "v7.0.0 Normal",
    "d16040ba857eb3fde842173d5d84372e915c4e63fa3ae8eed6852f93255e3792":
        "v7.0.0 Skyblock",
    "0b4ec6bc293f5cbf29d404b77e8e3e7bbb353c467bc22f5f88de9a6c1a07df6f":
        "v7.0.0 Hardcore",
    "a7bfae2d4027099b6059434e2194b397a6fa96afc2a34c2cd74a56803ca3431b":
        "v7.0.0 Normal CF zip (not the mrpack)",
    "4211073fd53d709b4afd1f2f265ec859d9ba4636b5696b25a1d5077dd6f2be13":
        "v7.0.0 Skyblock CF zip (not the mrpack)",
    "250a7b5e3f115dac165573be9cc86b0811ce45a96ac8213e76724bfea7c71f22":
        "v7.0.0 Hardcore CF zip (not the mrpack)",    "d30fc9183294ee44eea8ac16f78827b63eb997964d27e1b8cee60b26b97a65b9":
        "v7.1.0 Normal",
    "fb0c492bc63bdbc0c398a0e82ccd36a72ab804e53f54aa6680bedb35bb3c70a0":
        "v7.1.0 Skyblock",
    "292dbf57dfe9ffb106ea56312f6c0217b2f1de2404d7f06978a38f1e11a82ffd":
        "v7.1.0 Hardcore",
    "84bc5d33681902b6eee6d56bacbc8a7b601c0e32ef1ffb4bb3e4bf2479b2b200":
        "v7.1.0 Normal CF zip (not the mrpack)",
    "cba8dbe884539e3c03719e28249d2508c2b0da6af510b9438f1e85df3b04fd1c":
        "v7.1.0 Skyblock CF zip (not the mrpack)",
    "3dbf5f3a237dcd1fa91c7fbcf29352d8d2c4f4a7c0e6bc25740efc559dd69abf":
        "v7.1.0 Hardcore CF zip (not the mrpack)",
    "a8eeca1d3af8b8d763bcc20f321272ffa9d77d6179203b891161b66205b989a9":
        "v7.2.0 Normal",
    "cea07c1d3e37efee4fc6976203f1947bd6e31e79807690f504d4b1e9c686228a":
        "v7.2.0 Skyblock",
    "496e9453c6727bba01276c9e668c7435fb668366c129dc6e6437246308ccfaf3":
        "v7.2.0 Hardcore",
    "8435cc7d3773396003467df1c40f1f416027966fc08d4852dcf22f5e3a63dfb6":
        "v7.2.0 Normal CF zip (not the mrpack)",
    "6a1ea12316309bef1f78cc878de50b2f0c605774e451439db5f95b65bba7e0da":
        "v7.2.0 Skyblock CF zip (not the mrpack)",
    "3805e2728596e498d6fa3ac4db874b41359ad2f0fa45595982d6cbadc4b49d4d":
        "v7.2.0 Hardcore CF zip (not the mrpack)",
    "24bb707429352eaa29076dde43fe82cf2bf5de8c1335e4bcd38c02aeb4b4683f":
        "v7.3.0 Normal",
    "97b641123a6470a036934a4160be7bc09c399e0adfd42d44cf6f0f405f491d38":
        "v7.3.0 Skyblock",
    "2cce2ea9924b6db068a5c95fde8f67ef4de16d278a33b656eb39bebc7e15d703":
        "v7.3.0 Hardcore",
    "7b5d722e312edd649f7782bf90f158d1cf52b3adcf28aaa8c653c79b17e40e92":
        "v7.3.0 Normal CF zip (not the mrpack)",
    "4827b71beb7c8836d29d2825f7f7d399449a166440fdfe458b2c29eee3a921cf":
        "v7.3.0 Skyblock CF zip (not the mrpack)",
    "7ca306dd60cc5ee6bd675da9b428e712c22391b6b0ba9514766a55eed7c3d655":
        "v7.3.0 Hardcore CF zip (not the mrpack)",
    "65a2f39bc22cddec67bf0fcd6e66d73f669d24f7ece7385c4b2b401f71a24810":
        "v7.4.0 Normal",
    "aa03629aed6aaa3fa8da9a8feb6658d9a43093faac3bbbc56af67e621e9c022c":
        "v7.4.0 Skyblock",
    "b9aca1f2a9b0e5c6ccaf3d172749e6fc201ab5405153a326b739fa62a16d4981":
        "v7.4.0 Hardcore",
    "40d2ce0a8dff79be8195e3c6d34fa9d85a186965618af89c88600a75167cd138":
        "v7.4.0 Normal CF zip (not the mrpack)",
    "942739019e48ff6dbc67a7d77595fc6ff4ad58685ef1a141f61855755f951b30":
        "v7.4.0 Skyblock CF zip (not the mrpack)",
    "b933e2de7cad610950ec289b93a2dd9500333076358847e51fd9541daea6e1d3":
        "v7.4.0 Hardcore CF zip (not the mrpack)",
    "bdb24449ec943b4c2f06347748b2139d22f06049472ba2e0bb2592ab40767074":
        "v7.5.0 Normal",
    "d0e6f7751e9592e33f584a88e0308056ecfcceb5c1524d721164b5f047787603":
        "v7.5.0 Skyblock",
    "947f86daefca9ac163c9c53831f0bcaffa155cac70db8908e01c4d5fca145fcd":
        "v7.5.0 Hardcore",
    "611cbfaf344c9ab252e80e1c0be79685d4066d425009eb28edcdd7bda125dfcf":
        "v7.5.0 Normal CF zip (not the mrpack)",
    "600137697f13d4784d62629323179568ef6c280771cd90060d2f32cb1a06d0e7":
        "v7.5.0 Skyblock CF zip (not the mrpack)",
    "4ff429ab210e0dc905cf38f4e51b67597426c4fc18fc8a0be55433e12d91011d":
        "v7.5.0 Hardcore CF zip (not the mrpack)",
    # v7.6.0 six packs (run67-68 tested these; v7.6.1 supersedes):
    "e4716b4b59086c3ca1e9c2126b6fdf2f2b0a58ebf95f448f43be96e8816bf86a":
        "v7.6.0 Normal",
    "3465f655c491430829a57e62391cfea659387bbc036966a5209af370d5869198":
        "v7.6.0 Skyblock",
    "b5140624b04192473185600941b2f797b205db590ae4f2ef74d8a707d6902afb":
        "v7.6.0 Hardcore",
    "606c7d159bab6a94114b0c3c8dfa951af928584c6da29ee802a40e30b59d4517":
        "v7.6.0 Normal CF zip (not the mrpack)",
    "0e1806b8c60ee76040f7ba41089a0eed2e19b6a338356295e98c1b8699d57ef1":
        "v7.6.0 Skyblock CF zip (not the mrpack)",
    "a3a3fd0b267923a9991b912894b2e4f73f9b0fda47aa1d0282f4aa978fccbedb":
        "v7.6.0 Hardcore CF zip (not the mrpack)",
    # v7.6.1 six packs (released Latest 2026-12-25; v7.6.2 supersedes):
    "e7e156367975818d742dbccd80edd73cbb9b400a268debe14b48cb4839f8ef70":
        "v7.6.1 Normal",
    "31ab438e1967e18c7a1620203526051b62d93e07753098fc6d145c4d43aab51a":
        "v7.6.1 Skyblock",
    "becffe372232ee8e6f3d53d17599a5df0f93088c880f74cf781f4f27f31605ab":
        "v7.6.1 Hardcore",
    "32fae2e3bc7f2d8151ca54e0a26b0825439826338a204cc377bcc20f0d912178":
        "v7.6.1 Normal CF zip (not the mrpack)",
    "4d972ee8772eff6cbe027fed7b921b5ee3f3177563d60550859f0726bfbd8b8f":
        "v7.6.1 Skyblock CF zip (not the mrpack)",
    "75e1f09b75af3de12e9f5f9e1be0ed2541e6a8d38731e698f59fccc8e599e351":
        "v7.6.1 Hardcore CF zip (not the mrpack)",
    # v7.6.2 six packs (released Latest 2026-12-27; v7.6.3 supersedes):
    "1447c1747553e4da6f5539aed8729e2e90f85701c315e8402abf4ad61f331d89":
        "v7.6.2 Normal",
    "578859b144ad284ff6e9b31783e13463d6335f61baf56512fa58652db74f06b1":
        "v7.6.2 Skyblock",
    "2ecb9e8800827979b8285be8b0679b8849fc89437aa5f0f3110bd4506a130cfa":
        "v7.6.2 Hardcore",
    "ead8f14f455107101a46aaa302b5a8e59519833b3e20306626403283ebdbff90":
        "v7.6.2 Normal CF zip (not the mrpack)",
    "c5d0fb07989992503a83d4b263e644c3d2550b1a2113b2f888538b979cfbc6f4":
        "v7.6.2 Skyblock CF zip (not the mrpack)",
    "b427859de524be4c8d4ed0955e41a8a786f71418727c1d0d96e971f91a4cdcd7":
        "v7.6.2 Hardcore CF zip (not the mrpack)",
    # v7.6.3 six packs (released Latest 2026-12-28; v7.6.4 supersedes):
    "48f92ecd87ffca5fd92e5a2e30518f05b3df1cecb72036c9d01dacc7c7fd3e96":
        "v7.6.3 Normal",
    "9eadabe5b819835ada5f91a7a771943b6b1a115e966125a48d1269d5163ef274":
        "v7.6.3 Skyblock",
    "1026cc2ac832427c0950286e77669601d32d667f435143ef579c22d0e2d66058":
        "v7.6.3 Hardcore",
    "4fbcbc0c3fce0f650d5348a4e3b1757d5ee7b43bc5b58b3eb74deac7b9dc21bd":
        "v7.6.3 Normal CF zip (not the mrpack)",
    "b0a679f10778be32dfb78c3dcdc4d68aa4915ce01d654b02ba29cc59074b0886":
        "v7.6.3 Skyblock CF zip (not the mrpack)",
    "fc944ff61c0d0ee2b43639567fb9b5fb90ed9df5ef502f67b925db380d1d83c9":
        "v7.6.3 Hardcore CF zip (not the mrpack)",
    # v7.6.4 six packs (released Latest 2026-12-28; v7.6.5 supersedes):
    "4cf6591e99760cc23ca948db4a8f2b014bc3156d43887e74e8d1d6ffddf00bc6":
        "v7.6.4 Normal",
    "ee60aee1cbfe9544bd15cf1e7f7bdefc2050d7e10f164e5b3ab301f954af1bda":
        "v7.6.4 Skyblock",
    "5323f9f944666a63ec95fc9108165246234468072fdfe2236a46fb012e3806a2":
        "v7.6.4 Hardcore",
    "60e2475911063c8c69e4e026e90d3f3ca393f01c53de3d1c3e29ed08d84a4472":
        "v7.6.4 Normal CF zip (not the mrpack)",
    "1d40c1893854f872b7d6335931d65dce43f0766d9813e52874ae43f8964751ab":
        "v7.6.4 Skyblock CF zip (not the mrpack)",
    "e72f027d28df1b44e10cbe1369874d01d9e0dfc8e181694cfba865d2981f54d0":
        "v7.6.4 Hardcore CF zip (not the mrpack)",
    # v7.6.5 six packs (released Latest 2026-12-28; v7.6.7 supersedes):
    "78103a4a60da6433c092c4a248d477cd91ff9e969d6a0c10164f35c37e34df73":
        "v7.6.5 Normal",
    "4eaf7066c1217c203b0c289058b157e2a7e37a3af581bc96d14fb3d6703a4487":
        "v7.6.5 Skyblock",
    "d2e063749dbdc2f34a634725ba9d340a8704b6659ba2006d58caa2d8f8fef680":
        "v7.6.5 Hardcore",
    "00d0204e49a31ad08817665f7724550276e0d93aab2d9d70f11038d8ffa3a7ff":
        "v7.6.5 Normal CF zip (not the mrpack)",
    "fdb703b82dc38b1affd03bc64280bbc2fe4a3016900fff24012fcd7496c97299":
        "v7.6.5 Skyblock CF zip (not the mrpack)",
    "ef5852c734e814a7f36b62709063085e530a85ca3e402cedf748c2ab12d51530":
        "v7.6.5 Hardcore CF zip (not the mrpack)",
    # v7.6.6 six packs (released Latest 2026-12-29; v7.6.7 supersedes):
    "465637eddc0cdb20439e1bed16a16b62ae29b9b9aea1f9da5413d5a809d3439f":
        "v7.6.6 Normal",
    "199df971911982474d57a181ac0ccf8f1f330f44d3c5c3a48ebfdf11da860953":
        "v7.6.6 Skyblock",
    "243bb27f00ef86d64205ca17c78c0e96b0b3e63e87cf2158adbaa2ea502085e0":
        "v7.6.6 Hardcore",
    "c8a9c1365ebe5f1184842db94f71f10ae2efa7c5a42cfeecae3e091e08351d73":
        "v7.6.6 Normal CF zip (not the mrpack)",
    "4774353e42c33edec4591e11b3aeeb09ef7553b81fc08e4cb6ec8e1532a0bc2a":
        "v7.6.6 Skyblock CF zip (not the mrpack)",
    "fa5f1afc27bcb05cfd01e9c85e244069216eb737ca1ab2e395b6ec631056313f":
        "v7.6.6 Hardcore CF zip (not the mrpack)",
    # v7.6.7 six packs (released Latest 2026-12-29; v7.6.9 supersedes):
    "a919eb68980d3173fb16add7774d74488cc00fe34cdcd094d112822efbe38a68":
        "v7.6.7 Normal",
    "de61442d9283a3ec89d152b145ba736d4d90631599fa60860347d2cf8c43f35e":
        "v7.6.7 Skyblock",
    "b594b6b4fca0f2e6c7739f9c68a3a3c114dc3b05f31199284cee7c2e2483f864":
        "v7.6.7 Hardcore",
    "95918ee41e2abe1e097f00fff22f5a950c490501b5ad5323fda575c785064c45":
        "v7.6.7 Normal CF zip (not the mrpack)",
    "584e086518d1e262ce5137fd177e41d756dac96cbbc582235c111c290deb4e62":
        "v7.6.7 Skyblock CF zip (not the mrpack)",
    "80384ef521383c67d86e71aab3e72eb94689b9fdf911010b38175dfd080ddb6c":
        "v7.6.7 Hardcore CF zip (not the mrpack)",
    # v7.6.8 six packs (released Latest 2026-12-29; v7.6.9 supersedes):
    "614e62965ab6cbe0db4ef5cd26d741b266e72489ec39721a0ac4d712ae5a627d":
        "v7.6.8 Normal",
    "9db9f1958df9e1903b293d2ec1ec322b3bd53692445cbd0879b2496d7fb6e275":
        "v7.6.8 Skyblock",
    "52c10fcdb5a797fdbb4c24fe8aa7f6123cbdbb3051dd9791f37c7c73a26d7db3":
        "v7.6.8 Hardcore",
    "8351a32e2ad544a80ad129e84e4c24b46882366552858b4277f3fdce0d5e36b4":
        "v7.6.8 Normal CF zip (not the mrpack)",
    "4786ac491c872c49f943a3c7b269ba9dda6c5a033c40f09ceb2492ced8d48ed4":
        "v7.6.8 Skyblock CF zip (not the mrpack)",
    "bd947521878f8044ca4eefc1af34a7712d26835d9baa6318e2efaeb189d5827a":
        "v7.6.8 Hardcore CF zip (not the mrpack)",
    # v7.6.9 six packs (released Latest 2026-12-29; v7.6.13 supersedes):
    "c74389c8d7cfa5962c4e839c64081f9ff74f50a3b1dc4967002127debca4efad":
        "v7.6.9 Normal",
    "ff7d36c67e1803671a9606c7fb3a087a5a4b3753435a6d7a95e7ac87ea6be6ad":
        "v7.6.9 Normal CF zip (not the mrpack)",
    "3340e3dbfa51f61bdcde7c1ac905db10f4e9a34811581d8232697297c07424c2":
        "v7.6.9 Skyblock",
    "135503655b2f36d2c340fc88b0d352b3d0bb70ff96ca6442dc76e928b4caf7ec":
        "v7.6.9 Skyblock CF zip (not the mrpack)",
    "5206848d0fe3d8d0308b1f303d98df88d9d0444d2067c4e6da9745c89b64878b":
        "v7.6.9 Hardcore",
    "e19fd849e3997338b5fe4ea4f54013d119b6cfb45e414c7083a1a877a5bd07e0":
        "v7.6.9 Hardcore CF zip (not the mrpack)",
    # v7.6.10 six packs (released Latest 2026-12-30; v7.6.13 supersedes):
    "03cca2862eee78355921caba4e70cc150c5552c9d42abe17907d761b2f53d6bb":
        "v7.6.10 Normal",
    "9376affd8e03f43a38971c1c93f63e299bd61ca25226a7d6f82bfc7b6e8e4e93":
        "v7.6.10 Normal CF zip (not the mrpack)",
    "d30c19b813aa69f6ef349d584891b817a5a1b316b51bb1f437e6b02029bfade0":
        "v7.6.10 Skyblock",
    "15e54a097533d70058d4ca352d8ffc156ad510e670d01ddd9221401cc507ccb5":
        "v7.6.10 Skyblock CF zip (not the mrpack)",
    "5dfd9051333406cfb4ba81a1cf5b88dbb611d25a0755847fabe271024c2449b8":
        "v7.6.10 Hardcore",
    "a12981c87d465c4903220df5a53f7a4623bb2ba0ac5ba90724e95f807871b6d8":
        "v7.6.10 Hardcore CF zip (not the mrpack)",
    # v7.6.11 six packs (released Latest 2026-12-30; v7.6.13 supersedes):
    "59688cbc3fc17f320545e3e6af568778a938513af08e0140e66ba854218bb22c":
        "v7.6.11 Normal",
    "fee62ccce61d67c8c10fb20b1b6071f8c72d534352c4130a7cc4c041b2d36de5":
        "v7.6.11 Normal CF zip (not the mrpack)",
    "15b1a5e967e86b42a7ad49c2663148e3245a4e906c52f9eae3f9bb82d16091e8":
        "v7.6.11 Skyblock",
    "187d72ba685666f8ff1596d380dbeae77ec305ff34e46ba2c25df0ee35e7f581":
        "v7.6.11 Skyblock CF zip (not the mrpack)",
    "a49d4791661287f4256308980d212d5c07142155a05bb7e5c2d228c180cc4f1a":
        "v7.6.11 Hardcore",
    "61945a3be3cdf4dc8eca45b036660d256e9a7372c257efa3f0a9e3dce4c3b4e2":
        "v7.6.11 Hardcore CF zip (not the mrpack)",
    # v7.6.12 six packs (released Latest 2026-12-31; v7.6.13 supersedes):
    "a7059dcfda490b0f36f9a3b5e2aeba2156da91d85799ff7a2be97d8577f327dc":
        "v7.6.12 Normal",
    "fd22c30024c59585d474aee7b0a555ce9282441525d175afa15aec75e996d257":
        "v7.6.12 Normal CF zip (not the mrpack)",
    "ea22ed10c2f15823e7aec97f6cd2ece80dfefb4f6f4b2c5088ff9a236698c5ca":
        "v7.6.12 Skyblock",
    "71afcfac2fa3ea4a0ebc7894ace78fab3577a17617da66f0dedf530dd19a6710":
        "v7.6.12 Skyblock CF zip (not the mrpack)",
    "a13153b2a5478d1a79d7c5ace430d1b34c465114a10db379e5befd6ba4d6c601":
        "v7.6.12 Hardcore",
    "680d1da7ac826b344c984fd6b30f39716645445076847f12091a7ffe5f700cca":
        "v7.6.12 Hardcore CF zip (not the mrpack)",
}
# Boss entity id for the summon+phase check (--boss-entity).
# Workflow default is starabyss:abyss_lord (registered v5.0 core);
# phase evidence keys on its announce lines, so any other id keeps
# boss_phase2/boss_phase3 red. Empty = knowing deferral: skyblock/
# hardcore evidence still collects, boss checks stay red. A TODO
# placeholder or malformed id fails prepare before any client starts.
BOSS_ENTITY_RE = re.compile(r"^[a-z0-9_.-]+:[a-z0-9_/.-]+$")


# URL path suffix each format must end with (asset naming:
# StarabyssChronicle-<Variant>-v7.6.13.mrpack / -v7.6.13-CF.zip).
FORMAT_SUFFIX = {"mrpack": ".mrpack", "cf": "-CF.zip"}


def build_matrix(env):
    """Pure-ish (unit-tested): returns (matrix_dict, [errors])."""
    fmt = (env.get("FORMAT") or "mrpack").strip().lower()
    if fmt not in FORMAT_SUFFIX:
        return None, [f"unknown format={fmt!r} (expected 'mrpack' "
                      "or 'cf'; the two install paths are separate "
                      "release cells, there is no third format)"]
    all_v = [
        {"variant": "normal", "url": env.get("NORMAL_URL", ""),
         "sha256": (env.get("NORMAL_SHA") or "").strip().lower()},
        {"variant": "skyblock", "url": env.get("SKYBLOCK_URL", ""),
         "sha256": (env.get("SKYBLOCK_SHA") or "").strip().lower()},
        {"variant": "hardcore", "url": env.get("HARDCORE_URL", ""),
         "sha256": (env.get("HARDCORE_SHA") or "").strip().lower()},
    ]
    boss = (env.get("BOSS_ENTITY") or "").strip()
    if boss and ("TODO" in boss or not BOSS_ENTITY_RE.match(boss)):
        return None, [f"BOSS_ENTITY={boss!r} is not a real namespaced "
                      "entity id (expected starabyss:abyss_lord; "
                      "leave empty only if Boss verification is "
                      "knowingly deferred, boss checks then stay "
                      "red)"]
    want = env.get("VARIANTS") or "all"
    if want not in ("all", "normal", "skyblock", "hardcore"):
        return None, [f"unknown variants={want!r}"]
    picked = [dict(v, format=fmt) for v in all_v
              if want == "all" or v["variant"] == want]
    errors = []
    try:
        cold = int(env.get("COLD_STARTS") or "3")
    except ValueError:
        cold = 0
    # Normal-only cold_starts=1 = quick-verify path (see docstring);
    # every other <3 combination keeps the >=3 成品规矩 gate.
    if cold < 3 and not (want == "normal" and cold == 1):
        errors.append(f"cold_starts={env.get('COLD_STARTS')!r} < 3: "
                      "成品规矩 requires >=3 cold starts per variant "
                      "(sole exception: variants=normal + "
                      "cold_starts=1 quick-verify)")
    suffix = FORMAT_SUFFIX[fmt]
    asset_tail = "-v7.6.13" + (".mrpack" if fmt == "mrpack" else "-CF.zip")
    for v in picked:
        # Path part only: a ?query must not fake or break the suffix.
        url_path = re.split(r"[?#]", v["url"])[0]
        if not v["url"]:
            errors.append(f"missing {fmt} URL for {v['variant']}: upload "
                          "v7.6.13 packs to a pre-release and paste the "
                          "asset URL")
        elif "v7.6.13" not in v["url"]:
            errors.append(f"{v['variant']} URL does not contain 'v7.6.13' "
                          f"({v['url'][:120]}): refusing to test a "
                          "possibly-old pack; expected asset name "
                          f"StarabyssChronicle-{v['variant'].title()}"
                          f"{asset_tail}")
        elif not url_path.endswith(suffix):
            errors.append(f"{v['variant']} URL path does not end with "
                          f"'{suffix}' for format={fmt} "
                          f"({v['url'][:120]}): format/URL mismatch -- "
                          "mrpack and CF zip are separate install "
                          "paths, refusing to let one format's run "
                          "silently test the other; expected asset "
                          f"name StarabyssChronicle-"
                          f"{v['variant'].title()}{asset_tail}")
        if v["sha256"].startswith(PLACEHOLDER.lower()) or not v["sha256"]:
            errors.append(f"{v['variant']} sha256 is still the placeholder: "
                          f"fill the real v7.6.13 {fmt} sha256 "
                          f"(Run workflow input {v['variant']}_sha256; "
                          "workflow defaults are the mrpack hashes, a "
                          "format=cf run must override all three)")
        elif v["sha256"] in KNOWN_OLD_SHA256:
            errors.append(f"{v['variant']} sha256 is the known "
                          f"{KNOWN_OLD_SHA256[v['sha256']]} hash: "
                          "that tests the OLD pack; fill the real "
                          f"v7.6.13 {fmt} sha256")
        elif not SHA_RE.match(v["sha256"]):
            errors.append(f"{v['variant']} sha256 {v['sha256'][:80]!r} is "
                          "not 64 lowercase hex chars")
    if errors:
        return None, errors
    return {"include": picked}, []


def main():
    matrix, errors = build_matrix(os.environ)
    if errors:
        for e in errors:
            print(f"::error::{e}", file=sys.stderr)
        sys.exit(1)
    print("matrix=" + json.dumps(matrix))


if __name__ == "__main__":
    main()
