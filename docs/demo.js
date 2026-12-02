const subjects = [
  'PAI', 'Pancasila', 'Bahasa', 'Matematika', 'Biologi', 'Fisika', 'Kimia',
  'Ekonomi', 'Geografi', 'Sosiologi', 'Sejarah', 'English', 'Matematika Lanjut', 'Sejarah Lanjut'
];

function period(nama, scores) {
  return { nama, kelas: '10A', nilai: subjects.map((mapel, index) => ({ mapel, nilai: scores[index] })) };
}

export const demoGrades = {
  status: 'ok',
  nama: 'Aruna Pradipta',
  tahunAjaran: '2026/2027',
  periode: [
    period('Semester Ganjil', ['90', '88', '91', '94', '89', '87', '90', '85', '88', '91', '86', '92', '', '']),
    period('Semester Genap', ['94', '91', '92', '96', '93', '89', '90', '88', '90', '92', '', '94', '', ''])
  ]
};
