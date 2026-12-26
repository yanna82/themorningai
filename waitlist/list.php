<?php
// The full waitlist. Opens only with the secret link from an alert, plus a password that is set on the
// first visit. To reset the password, delete waitlist-data/list-pass.txt in Hostinger's File Manager.

require __DIR__ . '/waitlist.php';

const REMEMBER = 30 * 24 * 3600; // seconds a device stays signed in
const TRIES = 10;                // wrong passwords allowed per 15 minutes

header('Cache-Control: no-store');
header('Referrer-Policy: no-referrer');
header('X-Robots-Tag: noindex, nofollow');
header("Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'");

function h(string $text): string
{
    return htmlspecialchars($text, ENT_QUOTES, 'UTF-8');
}

function show(string $body): void
{
    header('Content-Type: text/html; charset=utf-8');
    echo '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        . '<meta name="viewport" content="width=device-width, initial-scale=1"><title>Waitlist | The Morning AI</title>'
        . '<style>body{margin:0 auto;max-width:720px;padding:32px 20px;background:#faf6ee;color:#16140f;font:16px/1.5 system-ui,sans-serif}'
        . 'h1{font:700 34px/1.2 Georgia,serif;margin:0 0 16px}a{color:#b83c0a}input,button{font:inherit;padding:10px 12px;border:1px solid #16140f}'
        . 'button{background:#16140f;color:#faf6ee;cursor:pointer}.error{color:#a01c00;font-weight:600}table{width:100%;border-collapse:collapse;margin-top:16px}'
        . 'th,td{text-align:left;padding:9px 8px 9px 0;border-bottom:1px solid #d9d0c0;overflow-wrap:anywhere}td:last-child,th:last-child{white-space:nowrap;padding-right:0}</style>'
        . '</head><body><h1>Waitlist</h1>' . $body . '</body></html>';
}

function token(int $until, string $key, string $hash): string
{
    return $until . '.' . hash_hmac('sha256', (string) $until, $key . $hash);
}

function main_list(): void
{
    $key = list_key();
    $given = is_string($_GET['key'] ?? null) ? $_GET['key'] : '';
    if ($key === '' || !hash_equals($key, $given)) {
        http_response_code(404);
        show('<p>Open this page from the link in a waitlist alert email.</p>');
        return;
    }
    $pass_file = data_dir() . '/list-pass.txt';
    $hash = is_file($pass_file) ? trim((string) file_get_contents($pass_file)) : '';
    $self = 'list.php?key=' . $key;

    $cookie = is_string($_COOKIE['waitlist'] ?? null) ? $_COOKIE['waitlist'] : '';
    $until = (int) $cookie;
    $signed_in = $hash !== '' && $until > time() && hash_equals(token($until, $key, $hash), $cookie);

    if (!$signed_in) {
        $error = '';
        if ($_SERVER['REQUEST_METHOD'] === 'POST') {
            $password = is_string($_POST['password'] ?? null) ? $_POST['password'] : '';
            [$error, $hash] = check_password($password, $pass_file, $hash);
            if ($error === '') {
                $until = time() + REMEMBER;
                setcookie('waitlist', token($until, $key, $hash), ['expires' => $until, 'path' => '/',
                    'secure' => true, 'httponly' => true, 'samesite' => 'Lax']);
                header('Location: ' . $self, true, 303);
                return;
            }
        }
        $new = $hash === '';
        show('<p>' . ($new ? 'First visit: choose a password of at least 10 characters.' : 'Enter your password.') . '</p>'
            . ($error ? '<p class="error">' . h($error) . '</p>' : '')
            . '<form method="post" action="' . h($self) . '"><input type="password" name="password" aria-label="Password" required autofocus autocomplete="'
            . ($new ? 'new-password' : 'current-password') . '"> <button>' . ($new ? 'Set password' : 'Open list') . '</button></form>');
        return;
    }

    $rows = signups();
    if (isset($_GET['csv'])) {
        header('Content-Type: text/csv; charset=utf-8');
        header('Content-Disposition: attachment; filename="waitlist.csv"');
        readfile(data_dir() . '/waitlist.csv');
        return;
    }
    $body = '<p>' . count($rows) . (count($rows) === 1 ? ' signup' : ' signups') . ', newest first. <a href="' . h($self . '&csv=1') . '">Download CSV</a></p>'
        . '<table><tr><th>Email</th><th>Signed up (UTC)</th></tr>';
    foreach (array_reverse($rows) as $row) {
        $body .= '<tr><td>' . h($row[1]) . '</td><td>' . h(substr($row[0], 0, 16)) . '</td></tr>';
    }
    show($body . '</table>');
}

// Sets the password on the first visit, checks it after that. Returns [error, password hash].
function check_password(string $password, string $pass_file, string $hash): array
{
    if ($hash === '') {
        if (strlen($password) < 10) {
            return ['Use at least 10 characters.', ''];
        }
        $hash = password_hash($password, PASSWORD_DEFAULT);
        save_private($pass_file, $hash);
        return ['', $hash];
    }
    $file = data_dir() . '/wrong-passwords.txt';
    $lock = fopen($file, 'c+');
    if (!$lock || !flock($lock, LOCK_EX)) {
        return ['Something went wrong. Please try again.', $hash];
    }
    $recent = array_filter(explode("\n", (string) stream_get_contents($lock)), fn($t) => (int) $t > time() - 900);
    if (count($recent) >= TRIES) {
        return ['Too many wrong passwords. Try again in 15 minutes.', $hash];
    }
    $good = password_verify($password, $hash);
    if (!$good) {
        $recent[] = (string) time();
    }
    ftruncate($lock, 0);
    rewind($lock);
    fwrite($lock, $good ? '' : implode("\n", $recent));
    fclose($lock);
    return [$good ? '' : 'Wrong password.', $hash];
}

try {
    main_list();
} catch (Throwable $err) {
    error_log('Waitlist: ' . $err->getMessage());
    http_response_code(500);
    show('<p>The list could not be opened. Please try again.</p>');
}
