/// What has to be sent so that the text on the other computer follows the text
/// field of the phone keyboard: first the backspaces, then the text.
class SoftKeyboardEdit {
  const SoftKeyboardEdit(this.backspaces, this.text, {this.restart = false});

  final int backspaces;
  final String text;

  /// The field has to be filled again before the next letter.
  final bool restart;
}

/// Compares the text field before and after a change by the phone keyboard.
///
/// [filler] is how many "1" the field starts with. Nobody typed them, they are
/// there so that backspace always has something to delete.
SoftKeyboardEdit softKeyboardEdit(
  String oldValue,
  String newValue, {
  required int filler,
}) {
  if (newValue.length == oldValue.length) return const SoftKeyboardEdit(0, '');
  if (newValue.length < oldValue.length) return const SoftKeyboardEdit(1, '');
  return SoftKeyboardEdit(0, newValue.substring(oldValue.length));
}
