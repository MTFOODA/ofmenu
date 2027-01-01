import 'package:flutter/services.dart';

import '../domain/field_rules.dart';
export '../domain/field_rules.dart';

class FieldInput extends TextInputFormatter {
  final FieldRule rule;
  const FieldInput(this.rule);

  @override
  TextEditingValue formatEditUpdate(
    TextEditingValue oldValue,
    TextEditingValue newValue,
  ) {
    final value = rule.normalize(newValue.text);
    // Reject a mixed paste as a whole so a price can never silently change.
    if (!rule.allows(value) &&
        !(newValue.text.length < oldValue.text.length &&
            !rule.allows(oldValue.text))) {
      return oldValue;
    }
    return value == newValue.text ? newValue : newValue.copyWith(text: value);
  }
}
