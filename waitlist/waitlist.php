<?php
// The Morning AI waitlist. Runs on Hostinger next to list.php.
// Saves each signup to waitlist-data/waitlist.csv, in the folder next to public_html, and emails
// an alert with the running total and a link to the full list.

const ALERT_TO = 'hello@themorningai.com';
const SITES = ['https://themorningai.com', 'https://www.themorningai.com']; // pages allowed to use the form
const HOSTS = ['waitlist.themorningai.com', 'themorningai.com', 'www.themorningai.com']; // where this script may run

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

// Secret part of the list link. Created by the first signup.
function list_key(bool $create = false): string
{
    $file = data_dir() . '/list-key.txt';
    if (!is_file($file)) {
        if (!$create) {
            return '';
        }
        save_private($file, bin2hex(random_bytes(24)));
    }
    return trim((string) file_get_contents($file));
}

function save_private(string $file, string $text): void
{
    if (file_put_contents($file, $text, LOCK_EX) === false) {
        throw new RuntimeException('Could not write ' . $file);
    }
    chmod($file, 0600);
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
        list_key(true);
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
    // The link carries the secret key, so the host must be one of ours, never whatever the visitor sent.
    $host = strtolower($_SERVER['HTTP_HOST'] ?? '');
    $host = in_array($host, HOSTS, true) ? $host : HOSTS[0];
    $folder = rtrim(str_replace('\\', '/', dirname($_SERVER['SCRIPT_NAME'] ?? '/')), '/');
    $body = "New signup: $email\n\nTotal on the waitlist: $total\n\n"
        . "See the full list: https://$host$folder/list.php?key=" . list_key() . "\n";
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

// list.php loads this file for its functions only.
if (realpath($_SERVER['SCRIPT_FILENAME'] ?? '') === __FILE__) {
    handle_signup();
}
