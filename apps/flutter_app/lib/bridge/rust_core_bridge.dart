// RAINA Rust Core Process & FFI Bridge (`raina-ai.exe` & `raina-agent.exe`)
// Author: Arinde Maurice
// Strictly local offline bridge — zero external AI APIs.

import 'dart:io';

class RustCoreBridge {
  final String workspaceRoot;

  const RustCoreBridge({required this.workspaceRoot});

  Future<String> runAgentInstruction(String instruction) async {
    final exe = '$workspaceRoot/target/release/raina-agent.exe';
    if (!File(exe).existsSync()) {
      return 'Build raina-agent.exe via cargo build --release first.';
    }
    final res = await Process.run(exe, ['run', instruction], workingDirectory: workspaceRoot);
    return res.stdout.toString().trim();
  }

  Future<String> runOfflineInference(String prompt) async {
    final exe = '$workspaceRoot/target/release/raina-ai.exe';
    if (!File(exe).existsSync()) {
      return 'Build raina-ai.exe via cargo build --release first.';
    }
    final res = await Process.run(exe, ['infer', '--prompt', prompt], workingDirectory: workspaceRoot);
    return res.stdout.toString().trim();
  }
}
