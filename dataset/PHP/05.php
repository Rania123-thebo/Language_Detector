<?php
require_once "config.php";

$conn = mysqli_connect($host, $user, $pass, $db);
$result = mysqli_query($conn, "SELECT * FROM users");
while ($row = mysqli_fetch_assoc($result)) {
    var_dump($row);
}
