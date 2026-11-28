interface Todo {
  id: number;
  title: string;
  done: boolean;
}

class TodoList {
  private items: Todo[] = [];

  add(title: string): Todo {
    const todo: Todo = { id: this.items.length + 1, title, done: false };
    this.items.push(todo);
    return todo;
  }

  complete(id: number): void {
    const t = this.items.find(i => i.id === id);
    if (t) t.done = true;
  }
}
