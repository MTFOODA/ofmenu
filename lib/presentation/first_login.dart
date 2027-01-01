import 'package:flutter/material.dart';

import '../application/controllers.dart';
import 'shared.dart';

class FirstLogin extends StatefulWidget {
  final String step, username;
  const FirstLogin(this.step, this.username, {super.key});
  @override
  State<FirstLogin> createState() => _FirstLoginState();
}

class _FirstLoginState extends State<FirstLogin> {
  final form = GlobalKey<FormState>();
  final password = TextEditingController(), confirm = TextEditingController();
  bool busy = false, hidden = true;
  String? failure;
  @override
  void dispose() {
    password.dispose();
    confirm.dispose();
    super.dispose();
  }

  Future<void> submit({bool link = false}) async {
    final setting = widget.step == 'password';
    if (busy || (setting && !form.currentState!.validate())) return;
    setState(() {
      busy = true;
      failure = null;
    });
    try {
      if (setting) {
        await context.repo.password(password.text);
        password.clear();
        confirm.clear();
        if (mounted) context.bloc.add(Refresh());
      } else if (link) {
        await context.repo.linkGoogle();
      } else {
        await context.bloc.run('finish_setup', {});
      }
    } catch (_) {
      if (mounted) {
        failure = setting
            ? context.t(
                'اختار كلمة مرور مختلفة عن السابقة وجرّب تاني.',
                'Choose a different password and try again.',
              )
            : context.t(
                'تعذّر الربط. تقدر تكمّل وتربطه من حسابي.',
                'Could not link Google. You can link it later in Account.',
              );
      }
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext c) {
    final t = c.t, setting = widget.step == 'password';
    final linked = !setting && c.repo.googleEnabled && c.repo.linked;
    return Scaffold(
      appBar: AppBar(
        actions: [
          const SettingsButtons(),
          IconButton(
            tooltip: t('خروج', 'Sign out'),
            onPressed: c.repo.signOut,
            icon: const Icon(Icons.logout),
          ),
        ],
      ),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(18),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 460),
              child: Form(
                key: form,
                child: panel([
                  const Center(child: Brand(large: true)),
                  Row(
                    children: [
                      Expanded(
                        child: LinearProgressIndicator(
                          value: setting ? 0.5 : 1,
                        ),
                      ),
                      const SizedBox(width: 12),
                      Text(setting ? '1 / 2' : '2 / 2'),
                    ],
                  ),
                  if (setting) ...[
                    title(t('اختار كلمة مرور جديدة', 'Set a new password')),
                    Text(
                      t(
                        'أول دخول لحساب @${widget.username}. اختار كلمة مرور مختلفة عن اللي استخدمتها للتسجيل.',
                        'Welcome @${widget.username}. Choose a password different from the one used to register.',
                      ),
                    ),
                    TextFormField(
                      controller: password,
                      obscureText: hidden,
                      autofillHints: const [AutofillHints.newPassword],
                      decoration: InputDecoration(
                        labelText: t('كلمة المرور الجديدة', 'New password'),
                        suffixIcon: IconButton(
                          onPressed: () => setState(() => hidden = !hidden),
                          icon: Icon(
                            hidden
                                ? Icons.visibility_outlined
                                : Icons.visibility_off_outlined,
                          ),
                        ),
                      ),
                      validator: (v) => (v?.trim().length ?? 0) < 8
                          ? t('٨ أحرف على الأقل', 'At least 8 characters')
                          : null,
                    ),
                    TextFormField(
                      controller: confirm,
                      obscureText: hidden,
                      onFieldSubmitted: (_) => submit(),
                      decoration: InputDecoration(
                        labelText: t('تأكيد كلمة المرور', 'Confirm password'),
                      ),
                      validator: (v) => v == password.text
                          ? null
                          : t('كلمتا المرور مختلفتان', 'Passwords must match'),
                    ),
                    FilledButton(
                      onPressed: busy ? null : () => submit(),
                      child: Text(t('حفظ ومتابعة', 'Save and continue')),
                    ),
                  ] else ...[
                    title(
                      linked
                          ? t('حساب Google مرتبط', 'Google is connected')
                          : t('ربط Google اختياري', 'Optional Google sign-in'),
                    ),
                    Text(
                      t(
                        'تم حفظ كلمة المرور. تقدر تدخل باسم المستخدم @${widget.username}.',
                        'Password saved. You can sign in with @${widget.username}.',
                      ),
                    ),
                    if (c.repo.googleEnabled && !linked) ...[
                      Text(
                        t(
                          'اربط حسابك للدخول بضغطة واحدة، أو اعمل ده لاحقًا من حسابي.',
                          'Link Google for easier sign-in or do this later from Account.',
                        ),
                      ),
                      FilledButton.icon(
                        onPressed: busy ? null : () => submit(link: true),
                        icon: const Icon(Icons.link),
                        label: Text(
                          t('ربط حساب Google', 'Link Google account'),
                        ),
                      ),
                    ],
                    OutlinedButton(
                      onPressed: busy ? null : () => submit(),
                      child: Text(
                        linked
                            ? t('متابعة', 'Continue')
                            : t('تخطّي ومتابعة', 'Skip and continue'),
                      ),
                    ),
                  ],
                  if (busy) const LinearProgressIndicator(),
                  if (failure != null)
                    Text(
                      failure!,
                      style: TextStyle(color: Theme.of(c).colorScheme.error),
                    ),
                ]),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
