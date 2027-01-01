import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../theme/app_theme.dart';
import '../theme/app_tokens.dart';
import 'motion.dart';

class RpTab {
  const RpTab(this.icon, this.selectedIcon, this.label, {this.badge = 0});
  final IconData icon;
  final IconData selectedIcon;
  final String label;
  final int badge;
}

/// The app's bottom tab bar: the selected icon springs into a tinted pill, every tap ticks the haptics, and tabs can
/// carry a count badge. It sits above the system gesture area (edge-to-edge).
class RpTabBar extends StatelessWidget {
  const RpTabBar({super.key, required this.tabs, required this.index, required this.onSelect});
  final List<RpTab> tabs;
  final int index;
  final ValueChanged<int> onSelect;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return DecoratedBox(
      decoration: BoxDecoration(
        color: c.surface,
        border: Border(top: BorderSide(color: c.border.withValues(alpha: 0.7), width: 0.6)),
        boxShadow: [BoxShadow(color: c.text.withValues(alpha: 0.05), blurRadius: 16, offset: const Offset(0, -4))],
      ),
      child: SafeArea(
        top: false,
        child: SizedBox(
          height: 66,
          child: Row(children: [
            for (final (i, tab) in tabs.indexed)
              Expanded(
                child: _TabItem(
                  tab: tab,
                  selected: i == index,
                  onTap: () {
                    HapticFeedback.selectionClick();
                    onSelect(i);
                  },
                ),
              ),
          ]),
        ),
      ),
    );
  }
}

class _TabItem extends StatelessWidget {
  const _TabItem({required this.tab, required this.selected, required this.onTap});
  final RpTab tab;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final animate = !(MediaQuery.maybeDisableAnimationsOf(context) ?? false);
    final color = selected ? c.primary : c.textMuted;
    return Semantics(
      button: true,
      selected: selected,
      label: tab.badge > 0 ? '${tab.label}, ${tab.badge} waiting' : tab.label,
      excludeSemantics: true,
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: onTap,
        child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
          AnimatedContainer(
            duration: const Duration(milliseconds: 320),
            curve: Curves.easeOutCubic,
            width: selected ? 60 : 44,
            height: 32,
            decoration: BoxDecoration(
              color: selected ? c.primarySoft : c.primarySoft.withValues(alpha: 0),
              borderRadius: BorderRadius.circular(AppRadius.pill),
            ),
            child: Center(
              child: TweenAnimationBuilder<double>(
                key: ValueKey(selected),
                tween: Tween(begin: selected && animate ? 0.6 : 1, end: 1),
                duration: const Duration(milliseconds: 650),
                curve: Curves.elasticOut,
                builder: (_, s, child) => Transform.scale(scale: s, child: child),
                child: CountBadge(
                  count: tab.badge,
                  child: Icon(selected ? tab.selectedIcon : tab.icon, color: color, size: 24),
                ),
              ),
            ),
          ),
          const SizedBox(height: 4),
          AnimatedDefaultTextStyle(
            duration: const Duration(milliseconds: 200),
            style: TextStyle(
              fontFamily: appFontFamily,
              fontSize: AppFontSize.xs,
              fontWeight: selected ? FontWeight.w600 : FontWeight.w500,
              color: color,
            ),
            child: Text(tab.label, maxLines: 1),
          ),
        ]),
      ),
    );
  }
}
