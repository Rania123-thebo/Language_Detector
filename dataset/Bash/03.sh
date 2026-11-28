case "$1" in
  start) echo "Starting" ;;
  stop) echo "Stopping" ;;
  *) echo "Usage: $0 {start|stop}" ;;
esac
