<?php
// The Morning AI waitlist. Runs on Hostinger.
// Saves each signup to waitlist-data/waitlist.csv, in the folder next to public_html, and emails
// an alert with the running total and where to find the full list behind the Hostinger login.

const ALERT_TO = 'hello@themorningai.com';
const SITES = ['https://themorningai.com', 'https://www.themorningai.com']; // pages allowed to use the form
const LOGIN = 'https://hpanel.hostinger.com/websites';

// The folder for signups. Never inside public_html, so nobody can download it.
function data_dir(): string
{
    $dir = __DIR__;
    // Climb above every public_html folder, in case a subdomain sits inside another site's.
    for ($at = __DIR__; dirname($at) !== $at; $at = dirname($at)) {
        if (basename($at) === 'public_html') {
            $dir = dirname($at);
        }
    }
    if ($dir === __DIR__) {
        throw new RuntimeException('No public_html folder found, so there is no safe place for signups.');
    }
    $dir .= '/waitlist-data';
    if (!is_dir($dir) && !mkdir($dir, 0700) && !is_dir($dir)) {
        throw new RuntimeException('Could not create ' . $dir);
    }
    return $dir;
}

// All signups as [time, email], oldest first.
function signups(): array
{
    $file = data_dir() . '/waitlist.csv';
    $rows = [];
    if (is_file($file) && ($in = fopen($file, 'r'))) {
        while (($row = fgetcsv($in, 0, ',', '"', '')) !== false) {
            if (count($row) === 2 && $row[0] !== 'Signed up (UTC)') {
                $rows[] = $row;
            }
        }
        fclose($in);
    }
    return $rows;
}

// Saves an address. Returns the new total, or 0 if it was already on the list.
function add_signup(string $email): int
{
    $dir = data_dir();
    $lock = fopen($dir . '/lock', 'c');
    if (!$lock || !flock($lock, LOCK_EX)) {
        throw new RuntimeException('Could not lock the list.');
    }
    try {
        $rows = signups();
        if (in_array($email, array_column($rows, 1), true)) {
            return 0;
        }
        $file = $dir . '/waitlist.csv';
        $line = (is_file($file) ? '' : "\"Signed up (UTC)\",Email\n") . gmdate('Y-m-d H:i:s') . ',' . $email . "\n";
        if (file_put_contents($file, $line, FILE_APPEND) !== strlen($line)) {
            throw new RuntimeException('Could not save the signup.');
        }
        chmod($file, 0600);
        return count($rows) + 1;
    } finally {
        fclose($lock);
    }
}

function send_alert(string $email, int $total): void
{
    $body = "New signup: $email\n\nTotal on the waitlist: $total\n\nFull list: " . LOGIN . "\n"
        . "Log in to Hostinger, open the File Manager of this website and go to:\n" . data_dir() . "/waitlist.csv\n"
        . "The waitlist-data folder is next to public_html, not inside it.\n";
    $headers = ['From' => 'The Morning AI waitlist <' . ALERT_TO . '>', 'Content-Type' => 'text/plain; charset=utf-8'];
    if (!mail(ALERT_TO, 'Waitlist: ' . $total . ($total === 1 ? ' signup' : ' signups'), $body, $headers)) {
        error_log('Waitlist alert could not be sent.');
    }
}

function answer(bool $ok, int $status = 200): void
{
    http_response_code($status);
    echo json_encode(['ok' => $ok]);
}

function handle_signup(): void
{
    header('Content-Type: application/json');
    header('Cache-Control: no-store');
    header('Vary: Origin');
    $origin = $_SERVER['HTTP_ORIGIN'] ?? '';
    if (in_array($origin, SITES, true)) {
        header('Access-Control-Allow-Origin: ' . $origin);
    }
    if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
        answer(false, 405);
        return;
    }
    if (!empty($_POST['website'])) { // hidden field, only bots fill it in
        answer(true);
        return;
    }
    $email = is_string($_POST['email'] ?? null) ? strtolower(trim($_POST['email'])) : '';
    // Must start with a letter or digit, so an entry can never run as a formula in a spreadsheet.
    if (strlen($email) > 254 || !preg_match('/^[a-z0-9]/D', $email) || strpbrk($email, "\",\r\n") !== false
        || !filter_var($email, FILTER_VALIDATE_EMAIL)) {
        answer(false, 422);
        return;
    }
    try {
        $total = add_signup($email);
    } catch (Throwable $err) {
        error_log('Waitlist: ' . $err->getMessage());
        answer(false, 500);
        return;
    }
    if ($total > 0) {
        send_alert($email, $total);
    }
    answer(true); // the same for a repeat, so nobody can test who is on the list
}

handle_signup();
