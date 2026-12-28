import 'package:material_ui/material_ui.dart';

/// Brand and status colours. They are the same in the light and dark theme.
class AppColors {
  static const primary = Color(0xFF2F6BFF); // blue: buttons, links, the selected page
  static const primaryDark = Color(0xFF1D4FD8);
  static const brandBlue = Color(0xFF22B8E6); // second colour of the brand gradient
  static const accent = Color(0xFF14B88A); // success, on time, present
  static const warning = Color(0xFFF59F0A); // late, pending
  static const danger = Color(0xFFEF4565); // absent, alert, error
  static const info = Color(0xFF22B8E6);
  static const purple = Color(0xFFD957C8);

  /// The brand gradient: logo, main buttons on the sign-in page, highlights.
  static const brand = LinearGradient(colors: [primary, brandBlue], begin: Alignment.topLeft, end: Alignment.bottomRight);
}

/// Spacing scale (8-pixel grid).
class AppSpace {
  static const xs = 4.0;
  static const sm = 8.0;
  static const md = 12.0;
  static const lg = 16.0;
  static const xl = 24.0;
  static const xxl = 32.0;
}

/// Corner radius scale.
class AppRadius {
  static const sm = 8.0;
  static const md = 12.0;
  static const lg = 18.0;
  static const xl = 24.0;
}

/// Motion: short and soft, no bouncing.
class AppMotion {
  static const fast = Duration(milliseconds: 150);
  static const normal = Duration(milliseconds: 220);
  static const slow = Duration(milliseconds: 320);
  static const enter = Duration(milliseconds: 480); // a card or section arriving on the page
  static const curve = Curves.easeOutCubic;
}

/// Neutral colours that change between the light and dark theme.
/// Read them with `context.colors`.
@immutable
class AppPalette extends ThemeExtension<AppPalette> {
  const AppPalette({
    required this.background,
    required this.sidebar,
    required this.surface,
    required this.surfaceHigh,
    required this.border,
    required this.hover,
    required this.textPrimary,
    required this.textSecondary,
    required this.textMuted,
    required this.skeleton,
    required this.skeletonHighlight,
  });

  final Color background;
  final Color sidebar;
  final Color surface;
  final Color surfaceHigh;
  final Color border;
  final Color hover;
  final Color textPrimary;
  final Color textSecondary;
  final Color textMuted;
  final Color skeleton;
  final Color skeletonHighlight;

  static const dark = AppPalette(
    background: Color(0xFF0A0F1C),
    sidebar: Color(0xFF0D1424),
    surface: Color(0xFF111A2E),
    surfaceHigh: Color(0xFF17223A),
    border: Color(0xFF243153),
    hover: Color(0xFF1A2742),
    textPrimary: Color(0xFFECEEF8),
    textSecondary: Color(0xFFA0A6C0),
    textMuted: Color(0xFF6B7190),
    skeleton: Color(0xFF17223A),
    skeletonHighlight: Color(0xFF243153),
  );

  static const light = AppPalette(
    background: Color(0xFFF3F6FC),
    sidebar: Color(0xFFFFFFFF),
    surface: Color(0xFFFFFFFF),
    surfaceHigh: Color(0xFFF0F0F8),
    border: Color(0xFFE4E5F0),
    hover: Color(0xFFF1F1FA),
    textPrimary: Color(0xFF12131D),
    textSecondary: Color(0xFF4A4F68),
    textMuted: Color(0xFF8B90A8),
    skeleton: Color(0xFFE9EAF3),
    skeletonHighlight: Color(0xFFF6F6FB),
  );

  @override
  AppPalette copyWith({
    Color? background,
    Color? sidebar,
    Color? surface,
    Color? surfaceHigh,
    Color? border,
    Color? hover,
    Color? textPrimary,
    Color? textSecondary,
    Color? textMuted,
    Color? skeleton,
    Color? skeletonHighlight,
  }) =>
      AppPalette(
        background: background ?? this.background,
        sidebar: sidebar ?? this.sidebar,
        surface: surface ?? this.surface,
        surfaceHigh: surfaceHigh ?? this.surfaceHigh,
        border: border ?? this.border,
        hover: hover ?? this.hover,
        textPrimary: textPrimary ?? this.textPrimary,
        textSecondary: textSecondary ?? this.textSecondary,
        textMuted: textMuted ?? this.textMuted,
        skeleton: skeleton ?? this.skeleton,
        skeletonHighlight: skeletonHighlight ?? this.skeletonHighlight,
      );

  @override
  AppPalette lerp(ThemeExtension<AppPalette>? other, double t) {
    if (other is! AppPalette) return this;
    Color mix(Color a, Color b) => Color.lerp(a, b, t)!;
    return AppPalette(
      background: mix(background, other.background),
      sidebar: mix(sidebar, other.sidebar),
      surface: mix(surface, other.surface),
      surfaceHigh: mix(surfaceHigh, other.surfaceHigh),
      border: mix(border, other.border),
      hover: mix(hover, other.hover),
      textPrimary: mix(textPrimary, other.textPrimary),
      textSecondary: mix(textSecondary, other.textSecondary),
      textMuted: mix(textMuted, other.textMuted),
      skeleton: mix(skeleton, other.skeleton),
      skeletonHighlight: mix(skeletonHighlight, other.skeletonHighlight),
    );
  }
}

extension ThemeContext on BuildContext {
  AppPalette get colors => Theme.of(this).extension<AppPalette>() ?? AppPalette.dark;
  bool get isDark => Theme.of(this).brightness == Brightness.dark;
  TextTheme get text => Theme.of(this).textTheme;
}

/// Numbers line up in tables and cards.
const tabularFigures = [FontFeature.tabularFigures()];

ThemeData buildDarkTheme() => buildTheme(Brightness.dark);
ThemeData buildLightTheme() => buildTheme(Brightness.light);

ThemeData buildTheme(Brightness brightness) {
  final dark = brightness == Brightness.dark;
  final c = dark ? AppPalette.dark : AppPalette.light;
  final scheme = (dark ? const ColorScheme.dark() : const ColorScheme.light()).copyWith(
    primary: AppColors.primary,
    onPrimary: Colors.white,
    secondary: AppColors.accent,
    onSecondary: Colors.white,
    error: AppColors.danger,
    surface: c.surface,
    onSurface: c.textPrimary,
    onSurfaceVariant: c.textSecondary,
    outline: c.border,
    outlineVariant: c.border,
  );
  final base = ThemeData(fontFamily: 'PlusJakartaSans', useMaterial3: true, brightness: brightness, colorScheme: scheme, scaffoldBackgroundColor: c.background);

  final text = base.textTheme.apply(fontFamily: 'PlusJakartaSans', bodyColor: c.textPrimary, displayColor: c.textPrimary);
  // Styles written by hand must name the font, or bold text falls back to the browser's default font.
  const family = 'PlusJakartaSans';

  OutlineInputBorder border(Color color, [double width = 1]) => _SoftInputBorder(
        borderRadius: BorderRadius.circular(AppRadius.md),
        borderSide: BorderSide(color: color, width: width),
      );

  return base.copyWith(
    extensions: [c],
    textTheme: text,
    hoverColor: c.hover,
    dividerColor: c.border,
    dividerTheme: DividerThemeData(color: c.border, thickness: 1, space: 1),
    iconTheme: IconThemeData(color: c.textSecondary),
    cardTheme: CardThemeData(
      color: c.surface,
      elevation: 0,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.lg), side: BorderSide(color: c.border)),
    ),
    appBarTheme: AppBarTheme(
      backgroundColor: c.background,
      foregroundColor: c.textPrimary,
      elevation: 0,
      scrolledUnderElevation: 0,
      titleTextStyle: text.titleMedium?.copyWith(fontWeight: FontWeight.w600),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: c.surfaceHigh,
      isDense: true,
      contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
      constraints: const BoxConstraints(minHeight: 54), // search boxes and dropdowns in one row get the same height
      hintStyle: TextStyle(fontFamily: family, color: c.textMuted),
      labelStyle: TextStyle(fontFamily: family, color: c.textSecondary),
      floatingLabelStyle: TextStyle(fontFamily: family, color: c.textSecondary, fontWeight: FontWeight.w600),
      prefixIconColor: c.textSecondary,
      suffixIconColor: c.textSecondary,
      border: border(c.border),
      enabledBorder: border(c.border),
      focusedBorder: border(AppColors.primary, 1.5),
      errorBorder: border(AppColors.danger),
      focusedErrorBorder: border(AppColors.danger, 1.5),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: AppColors.primary,
        foregroundColor: Colors.white,
        minimumSize: const Size(0, 46),
        padding: const EdgeInsets.symmetric(horizontal: 20),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.md)),
        textStyle: const TextStyle(fontFamily: family, fontWeight: FontWeight.w700),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: c.textPrimary,
        minimumSize: const Size(0, 44),
        side: BorderSide(color: c.border),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.md)),
      ),
    ),
    textButtonTheme: TextButtonThemeData(style: TextButton.styleFrom(foregroundColor: AppColors.primary)),
    iconButtonTheme: IconButtonThemeData(
      style: IconButton.styleFrom(
        foregroundColor: c.textSecondary,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.md)),
      ),
    ),
    checkboxTheme: CheckboxThemeData(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(4)),
      side: BorderSide(color: c.textMuted),
    ),
    chipTheme: ChipThemeData(
      backgroundColor: c.surface,
      side: BorderSide(color: c.border),
      labelStyle: TextStyle(color: c.textPrimary, fontSize: 13),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
    ),
    dialogTheme: DialogThemeData(
      backgroundColor: c.surface,
      surfaceTintColor: Colors.transparent,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.xl), side: BorderSide(color: c.border)),
    ),
    bottomSheetTheme: BottomSheetThemeData(
      backgroundColor: c.surface,
      surfaceTintColor: Colors.transparent,
      showDragHandle: true,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(AppRadius.xl))),
    ),
    popupMenuTheme: PopupMenuThemeData(
      color: c.surface,
      surfaceTintColor: Colors.transparent,
      elevation: 8,
      shadowColor: Colors.black.withValues(alpha: dark ? 0.5 : 0.12),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.md), side: BorderSide(color: c.border)),
    ),
    menuTheme: MenuThemeData(
      style: MenuStyle(
        backgroundColor: WidgetStatePropertyAll(c.surface),
        side: WidgetStatePropertyAll(BorderSide(color: c.border)),
      ),
    ),
    snackBarTheme: SnackBarThemeData(
      backgroundColor: c.surfaceHigh,
      contentTextStyle: TextStyle(fontFamily: family, color: c.textPrimary),
      behavior: SnackBarBehavior.floating,
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: c.sidebar,
      surfaceTintColor: Colors.transparent,
      height: 66,
      indicatorColor: AppColors.primary.withValues(alpha: 0.16),
      iconTheme: WidgetStateProperty.resolveWith(
        (s) => IconThemeData(color: s.contains(WidgetState.selected) ? AppColors.primary : c.textSecondary),
      ),
      labelTextStyle: WidgetStateProperty.resolveWith(
        (s) => TextStyle(fontFamily: family, 
          fontSize: 11,
          fontWeight: s.contains(WidgetState.selected) ? FontWeight.w600 : FontWeight.w500,
          color: s.contains(WidgetState.selected) ? c.textPrimary : c.textSecondary,
        ),
      ),
    ),
    tooltipTheme: TooltipThemeData(
      waitDuration: const Duration(milliseconds: 400),
      decoration: BoxDecoration(
        color: dark ? const Color(0xFF2A2F4A) : const Color(0xFF1B1D2C),
        borderRadius: BorderRadius.circular(AppRadius.sm),
      ),
      textStyle: const TextStyle(color: Colors.white, fontSize: 12),
    ),
    progressIndicatorTheme: const ProgressIndicatorThemeData(color: AppColors.primary),
    scrollbarTheme: ScrollbarThemeData(
      thumbColor: WidgetStatePropertyAll(c.textMuted.withValues(alpha: 0.35)),
      radius: const Radius.circular(8),
      thickness: const WidgetStatePropertyAll(6),
    ),
  );
}


/// A rounded box border whose small label sits inside the box, not on the border line.
/// (On the line the label was cut off wherever the field touched the top of its area.)
class _SoftInputBorder extends OutlineInputBorder {
  const _SoftInputBorder({super.borderSide, super.borderRadius});

  @override
  bool get isOutline => false;

  @override
  _SoftInputBorder copyWith({BorderSide? borderSide, BorderRadius? borderRadius, double? gapPadding}) =>
      _SoftInputBorder(borderSide: borderSide ?? this.borderSide, borderRadius: borderRadius ?? this.borderRadius);
}
