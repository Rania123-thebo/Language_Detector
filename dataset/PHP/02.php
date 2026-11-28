<?php
$name = $_POST["name"] ?? "guest";
if (isset($_SESSION["user"])) {
    echo "Welcome back, " . $_SESSION["user"];
} else {
    echo "Hello " . htmlspecialchars($name);
}
