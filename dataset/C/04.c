#define MAX 10
#include <stdio.h>

int main() {
    int arr[MAX];
    for (int i = 0; i < MAX; i++) {
        arr[i] = i * i;
        printf("%d ", arr[i]);
    }
    return 0;
}
