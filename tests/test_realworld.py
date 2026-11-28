# Held-out, realistic snippets of the kind a teacher / student would paste.
# Written AFTER the rules, never used to tune them one by one.
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import analyze

T = [
("C","#include <stdio.h>\nint main(){\n int n,i,f=1;\n scanf(\"%d\",&n);\n for(i=1;i<=n;i++) f*=i;\n printf(\"%d\",f);\n return 0;\n}"),
("C","#include<stdio.h>\n#include<string.h>\nvoid main(){ char s[20]; gets(s); printf(\"%d\", strlen(s)); }"),
("C","int arr[5] = {1,2,3,4,5};\nfor (int i = 0; i < 5; i++) {\n    printf(\"%d\\n\", arr[i]);\n}"),
("C","struct student {\n  char name[20];\n  int roll;\n};\nint main() {\n  struct student s1;\n  printf(\"Enter name\");\n  scanf(\"%s\", s1.name);\n  return 0;\n}"),
("C++","#include <iostream>\nusing namespace std;\nint main() {\n int a, b;\n cin >> a >> b;\n cout << a + b << endl;\n return 0;\n}"),
("C++","#include <vector>\n#include <algorithm>\nint main() {\n  std::vector<int> v = {3,1,2};\n  std::sort(v.begin(), v.end());\n  for (auto x : v) std::cout << x;\n}"),
("C++","class Shape {\npublic:\n  virtual double area() = 0;\n};\nclass Circle : public Shape {\n  double r;\npublic:\n  Circle(double r) : r(r) {}\n  double area() override { return 3.14 * r * r; }\n};"),
("C++","template <typename T>\nT maxOf(T a, T b) { return a > b ? a : b; }"),
("Java","public class Hello {\n  public static void main(String[] args) {\n    System.out.println(\"Hello\");\n  }\n}"),
("Java","import java.util.Scanner;\npublic class Sum {\n  public static void main(String[] a) {\n    Scanner sc = new Scanner(System.in);\n    int x = sc.nextInt();\n    System.out.println(x * 2);\n  }\n}"),
("Java","public class Student {\n  private String name;\n  public Student(String name) { this.name = name; }\n  public String getName() { return name; }\n}"),
("Java","for (int i = 0; i < 10; i++) {\n    System.out.println(i);\n}"),
("Java","List<String> list = new ArrayList<>();\nlist.add(\"a\");\nfor (String s : list) {\n    System.out.println(s);\n}"),
("Java","interface Animal { void sound(); }\nclass Dog implements Animal {\n  public void sound() { System.out.println(\"Woof\"); }\n}"),
("Python","name = input('Enter name: ')\nprint('Hello', name)"),
("Python","def factorial(n):\n    if n == 0:\n        return 1\n    return n * factorial(n-1)\n\nprint(factorial(5))"),
("Python","import random\nnums = [random.randint(1,10) for _ in range(5)]\nprint(sorted(nums))"),
("Python","class Student:\n    def __init__(self, name):\n        self.name = name\n    def show(self):\n        print(self.name)"),
("Python","for i in range(1, 11):\n    print(i)"),
("Python","with open('a.txt') as f:\n    data = f.read()\nprint(len(data))"),
("Python","try:\n    x = int(input())\nexcept ValueError:\n    print('bad')"),
("Python","a = 10\nb = 20\nprint(a + b)"),
("Python","while True:\n    x = input()\n    if x == 'q':\n        break"),
("JavaScript","let x = 10;\nlet y = 20;\nconsole.log(x + y);"),
("JavaScript","document.getElementById('btn').addEventListener('click', function() {\n  alert('hi');\n});"),
("JavaScript","const arr = [1,2,3];\nconst sq = arr.map(n => n * n);\nconsole.log(sq);"),
("JavaScript","function greet(name) {\n  return 'Hello ' + name;\n}\nconsole.log(greet('Ali'));"),
("JavaScript","fetch('/api').then(r => r.json()).then(d => console.log(d));"),
("JavaScript","class Car {\n  constructor(make) { this.make = make; }\n  drive() { console.log(this.make); }\n}"),
("JavaScript","var i = 0;\nwhile (i < 5) {\n  console.log(i);\n  i++;\n}"),
("C#","using System;\nnamespace App {\n  class Program {\n    static void Main(string[] args) {\n      Console.WriteLine(\"Hi\");\n    }\n  }\n}"),
("C#","public class Person {\n  public string Name { get; set; }\n  public int Age { get; set; }\n}"),
("C#","List<int> nums = new List<int>();\nnums.Add(1);\nforeach (var n in nums) {\n  Console.WriteLine(n);\n}"),
("Go","package main\nimport \"fmt\"\nfunc main() {\n  x := 5\n  fmt.Println(x)\n}"),
("Go","func add(a int, b int) int {\n  return a + b\n}"),
("Rust","fn main() {\n  let mut v = Vec::new();\n  v.push(1);\n  println!(\"{:?}\", v);\n}"),
("Rust","struct Point { x: i32, y: i32 }\nimpl Point {\n  fn new(x: i32, y: i32) -> Self { Point { x, y } }\n}"),
("PHP","<?php\n$name = $_POST['name'];\necho \"Hello \" . $name;\n?>"),
("PHP","<?php\nfunction add($a, $b) {\n  return $a + $b;\n}\necho add(1, 2);"),
("PHP","<html>\n<body>\n<?php echo 'Hi'; ?>\n</body>\n</html>"),
("SQL","SELECT name, age FROM students WHERE age > 18 ORDER BY name;"),
("SQL","UPDATE users SET name = 'Ali' WHERE id = 3;"),
("SQL","DELETE FROM orders WHERE id = 5;"),
("SQL","SELECT c.name, COUNT(o.id) FROM customers c JOIN orders o ON c.id = o.cid GROUP BY c.name;"),
("SQL","CREATE DATABASE school;\nUSE school;\nCREATE TABLE students (id INT, name VARCHAR(50));"),
("HTML","<h1>Hello</h1>\n<p>This is a paragraph</p>"),
("HTML","<form action=\"/s\" method=\"post\">\n<input type=\"text\" name=\"a\">\n<button>Go</button>\n</form>"),
("HTML","<!DOCTYPE html>\n<html>\n<head>\n<style>\nbody { color: red; }\n</style>\n</head>\n<body>\n<script>\nalert(1);\n</script>\n</body>\n</html>"),
("HTML","<table>\n<tr><td>1</td><td>2</td></tr>\n</table>"),
("CSS",".box {\n  width: 100px;\n  height: 100px;\n  background: pink;\n}"),
("CSS","* { box-sizing: border-box; }"),
("JSON","{\"a\": [1, 2, {\"b\": null}]}"),
("Ruby","puts 'Hello'\nname = gets\nputs name"),
("Ruby","def add(a, b)\n  a + b\nend\nputs add(1, 2)"),
("Bash","#!/bin/bash\necho \"Hello\"\nread name\necho \"Hi $name\""),
("Bash","for i in {1..5}\ndo\n  echo $i\ndone"),
("Kotlin","fun main() {\n    println(\"Hello\")\n}"),
("Kotlin","fun main(args: Array<String>) {\n    val x = 5\n    println(x)\n}"),
("Swift","import Foundation\nlet x = 5\nprint(x)"),
("Swift","var greeting = \"Hello\"\nfunc sayHi(name: String) -> String {\n    return \"Hi \\(name)\"\n}"),
("TypeScript","let age: number = 25;\nlet names: string[] = ['a'];"),
("TypeScript","function add(a: number, b: number): number {\n  return a + b;\n}"),
("Python","x = 5\nif x > 3:\n    print('big')\nelse:\n    print('small')"),
("Python","def add(a, b):\n    return a // b"),
]


class RealWorldSnippets(unittest.TestCase):
    def test_each_snippet(self):
        wrong = []
        for expected, code in T:
            got = analyze(code)["result"]
            if got != expected:
                wrong.append((expected, got, code[:40]))
        self.assertEqual(wrong, [])


if __name__ == "__main__":
    unittest.main()
