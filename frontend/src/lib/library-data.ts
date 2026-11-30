export const campuses = [
  { id: "north", name: "North Campus", city: "Helsinki" },
  { id: "central", name: "Central Campus", city: "Helsinki" },
  { id: "tech", name: "Tech Campus", city: "Espoo" },
  { id: "medical", name: "Medical Campus", city: "Meilahti" },
];

export const catalog = [
  { title: "Introduction to Algorithms", author: "Cormen, Leiserson, Rivest, Stein", isbn: "978-0262046305", genre: "Computer Science", campuses: { north: 2, central: 0, tech: 5, medical: 0 } },
  { title: "Designing Data-Intensive Applications", author: "Martin Kleppmann", isbn: "978-1449373320", genre: "Computer Science", campuses: { north: 1, central: 1, tech: 3, medical: 0 } },
  { title: "Gray's Anatomy for Students", author: "Richard Drake", isbn: "978-0323393041", genre: "Medicine", campuses: { north: 0, central: 0, tech: 0, medical: 4 } },
  { title: "The Structure of Scientific Revolutions", author: "Thomas S. Kuhn", isbn: "978-0226458120", genre: "Philosophy", campuses: { north: 0, central: 0, tech: 0, medical: 0 } },
  { title: "Principles of Economics", author: "N. Gregory Mankiw", isbn: "978-0357038314", genre: "Economics", campuses: { north: 3, central: 2, tech: 0, medical: 0 } },
  { title: "Distributed Systems", author: "Maarten van Steen, Andrew Tanenbaum", isbn: "978-9081540629", genre: "Computer Science", campuses: { north: 0, central: 1, tech: 2, medical: 0 } },
] as const;

export type CampusId = keyof (typeof catalog)[number]["campuses"];
export const campusName = (id: string) => campuses.find((c) => c.id === id)?.name ?? id;
