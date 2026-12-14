import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'providers.dart';

/// Light, dark or follow the device. Saved on this device. Dark is the default.
class ThemeModeController extends Notifier<ThemeMode> {
  static const _key = 'theme_mode';

  @override
  ThemeMode build() {
    final saved = ref.read(sharedPreferencesProvider).getString(_key);
    return ThemeMode.values.firstWhere((m) => m.name == saved, orElse: () => ThemeMode.dark);
  }

  void set(ThemeMode mode) {
    state = mode;
    ref.read(sharedPreferencesProvider).setString(_key, mode.name);
  }

  /// Switches between light and dark, based on what is showing now.
  void toggle(Brightness showing) => set(showing == Brightness.dark ? ThemeMode.light : ThemeMode.dark);
}

final themeModeProvider = NotifierProvider<ThemeModeController, ThemeMode>(ThemeModeController.new);

/// Sidebar collapsed to icons on desktop. Saved on this device.
class SidebarController extends Notifier<bool> {
  static const _key = 'sidebar_collapsed';

  @override
  bool build() => ref.read(sharedPreferencesProvider).getBool(_key) ?? false;

  void toggle() {
    state = !state;
    ref.read(sharedPreferencesProvider).setBool(_key, state);
  }
}

final sidebarCollapsedProvider = NotifierProvider<SidebarController, bool>(SidebarController.new);
