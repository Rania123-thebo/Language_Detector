async function loadUsers() {
  const res = await fetch("/api/users");
  const users = await res.json();
  users.forEach(u => console.log(u.name));
}
loadUsers();
