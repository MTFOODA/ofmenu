import 'package:flutter/material.dart';

import 'shared.dart';
import 'field_input.dart';

class AuthPage extends StatefulWidget {
  const AuthPage({super.key});
  @override
  State<AuthPage> createState() => _AuthState();
}

class _AuthState extends State<AuthPage> {
  final form = GlobalKey<FormState>();
  final fields = List.generate(5, (_) => TextEditingController());
  bool register = false, busy = false, hide = true;
  @override
  void dispose() {
    for (final f in fields) {
      f.dispose();
    }
    super.dispose();
  }

  Future<void> submit({bool google = false}) async {
    if (busy || (!google && !form.currentState!.validate())) return;
    setState(() => busy = true);
    final c = context;
    try {
      final email = fields[0].text.trim(), password = fields[1].text;
      if (google) {
        await c.repo.google();
      } else if (register) {
        final active = await c.repo.register(
          email,
          password,
          fields[2].text.trim(),
          fields[3].text.trim(),
          fields[4].text.trim().toLowerCase(),
        );
        if (!active && c.mounted) {
          setState(() => register = false);
          c.toast(
            c.t(
              'افتح رسالة التأكيد في بريدك، ثم سجّل الدخول',
              'Check your inbox, confirm your email and sign in.',
            ),
          );
        }
      } else {
        await c.repo.signIn(fields[4].text.trim().toLowerCase(), password);
      }
    } catch (_) {
      if (c.mounted) {
        c.toast(
          c.t(
            'تعذّر الدخول. راجع البيانات وتأكيد البريد والاتصال.',
            'Check your details, email confirmation and connection.',
          ),
        );
      }
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext c) {
    final t = c.t;
    Widget field(
      int index,
      String label,
      IconData icon,
      TextInputType type,
    ) => TextFormField(
      key: ValueKey(index),
      controller: fields[index],
      inputFormatters: [
        if (index == 2) const FieldInput(FieldRule.person),
        if (index == 3) const FieldInput(FieldRule.phone),
        if (index == 0) const FieldInput(FieldRule.email),
        if (index == 4) const FieldInput(FieldRule.username),
      ],
      keyboardType: type,
      obscureText: index == 1 && hide,
      textInputAction: index == 1 ? TextInputAction.done : TextInputAction.next,
      onFieldSubmitted: index == 1 ? (_) => submit() : null,
      autofillHints: [
        [
          AutofillHints.email,
          register ? AutofillHints.newPassword : AutofillHints.password,
          AutofillHints.name,
          AutofillHints.telephoneNumber,
          AutofillHints.username,
        ][index],
      ],
      decoration: InputDecoration(
        labelText: label,
        prefixIcon: Icon(icon),
        suffixIcon: index == 1
            ? IconButton(
                onPressed: () => setState(() => hide = !hide),
                icon: Icon(
                  hide
                      ? Icons.visibility_outlined
                      : Icons.visibility_off_outlined,
                ),
              )
            : null,
      ),
      validator: (v) {
        final value = v?.trim() ?? '';
        if (value.isEmpty) return t('مطلوب', 'Required');
        if (index == 2 && !FieldRule.person.valid(value)) {
          return t(
            'حروف عربية أو إنجليزية فقط',
            'Use Arabic or English letters',
          );
        }
        if (index == 3 && !FieldRule.phone.valid(value)) {
          return t('من ٧ إلى ١٥ رقم', '7 to 15 digits');
        }
        if (index == 4 && !RegExp(r'^[a-zA-Z0-9_ ]{3,32}$').hasMatch(value)) {
          return t(
            '٣ إلى ٣٢ حرف إنجليزي أو رقم أو _',
            'Use 3–32 letters, digits or _',
          );
        }
        if (index == 0 && !FieldRule.email.valid(value)) {
          return t('بريد غير صحيح', 'Invalid email');
        }
        if (index == 1 && register && value.length < 8) {
          return t('٨ أحرف على الأقل', 'At least 8 characters');
        }
        return null;
      },
    );
    final card = ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: 460),
      child: Card(
        child: Padding(
          padding: EdgeInsets.all(MediaQuery.sizeOf(c).width < 450 ? 20 : 34),
          child: Form(
            key: form,
            child: AutofillGroup(
              child: stack([
                const Center(child: Brand(large: true)),
                const SizedBox(height: 4),
                title(
                  register
                      ? t('حساب جديد', 'Create an account')
                      : t('أهلًا بعودتك', 'Welcome back'),
                ),
                Text(
                  register
                      ? t(
                          'سجّل بياناتك عشان تبدأ طلبك',
                          'Sign up to place your first order',
                        )
                      : t(
                          'سجّل الدخول لمتابعة طلباتك',
                          'Sign in to manage your orders',
                        ),
                ),
                if (register) ...[
                  field(
                    2,
                    t('الاسم', 'Name'),
                    Icons.person_outline,
                    TextInputType.name,
                  ),
                  field(
                    3,
                    t('الموبايل', 'Phone'),
                    Icons.phone_outlined,
                    TextInputType.phone,
                  ),
                ],
                if (register)
                  field(
                    0,
                    t('البريد الإلكتروني', 'Email'),
                    Icons.alternate_email,
                    TextInputType.emailAddress,
                  ),
                field(
                  4,
                  t('اسم المستخدم', 'Username'),
                  Icons.person_outline,
                  TextInputType.text,
                ),
                field(
                  1,
                  t('كلمة المرور', 'Password'),
                  Icons.lock_outline,
                  TextInputType.visiblePassword,
                ),
                FilledButton(
                  onPressed: busy ? null : () => submit(),
                  child: busy
                      ? const SizedBox.square(
                          dimension: 20,
                          child: CircularProgressIndicator(),
                        )
                      : Text(
                          register
                              ? t('إنشاء حساب', 'Create account')
                              : t('تسجيل الدخول', 'Sign in'),
                        ),
                ),
                if (c.repo.googleEnabled)
                  OutlinedButton.icon(
                    onPressed: busy ? null : () => submit(google: true),
                    icon: const Icon(Icons.account_circle_outlined),
                    label: Text(
                      t('المتابعة باستخدام Google', 'Continue with Google'),
                    ),
                  ),
                TextButton(
                  onPressed: busy
                      ? null
                      : () => setState(() {
                          register = !register;
                          form.currentState?.reset();
                        }),
                  child: Text(
                    register
                        ? t(
                            'عندك حساب؟ سجّل الدخول',
                            'Already registered? Sign in',
                          )
                        : t(
                            'أول مرة هنا؟ أنشئ حساب',
                            'New here? Create account',
                          ),
                  ),
                ),
              ]),
            ),
          ),
        ),
      ),
    );
    return Scaffold(
      body: DecoratedBox(
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [
              amber.withValues(alpha: .18),
              Colors.transparent,
              Colors.deepOrange.withValues(alpha: .12),
            ],
          ),
        ),
        child: SafeArea(
          child: LayoutBuilder(
            builder: (context, limits) => SingleChildScrollView(
              child: ConstrainedBox(
                constraints: BoxConstraints(minHeight: limits.maxHeight),
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    const Align(
                      alignment: AlignmentDirectional.centerEnd,
                      child: Padding(
                        padding: EdgeInsets.all(12),
                        child: SettingsButtons(),
                      ),
                    ),
                    Padding(
                      padding: const EdgeInsets.fromLTRB(16, 10, 16, 48),
                      child: card,
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
