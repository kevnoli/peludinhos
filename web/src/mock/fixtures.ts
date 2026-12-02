/**
 * Seed data for the mockup. Names come from the group's posts; everything
 * else (dates, places, amounts, phone numbers) is invented.
 */
import { dogPortrait, type PortraitStyle } from '@/lib/portrait'
import type {
  Dog,
  DogStatus,
  FinanceEntry,
  Foster,
  Fundraiser,
  Settings,
  TimelineEntry,
} from '@/types/models'

const BG = ['#FFF3E6', '#F8D2A8', '#E6F0E3', '#FDE3EA', '#FFF7D6']

/** Fills up to 3 placeholder photos per dog (same dog, other backgrounds) so the gallery has something to swipe. */
function photos(id: string, styles: PortraitStyle[]) {
  const all = [...styles]
  for (let k = 1; all.length < 3; k++) {
    const bg = BG[(BG.indexOf(styles[0].bg) + k * 2) % BG.length]
    all.push({ ...styles[0], bg })
  }
  return all.map((st, i) => ({ id: `${id}-p${i}`, url: dogPortrait(st) }))
}

type Seed = Omit<Dog, 'id' | 'slug' | 'photos'> & { look: PortraitStyle[] }

const seeds: Seed[] = [
  {
    name: 'Billi',
    sex: 'male',
    age_estimate: '2-3 anos',
    size: 'small',
    traits: { docile: true, neutered: true, dewormed: true, deparasitized: true },
    found_at: 'Praça da Matriz, amarrado num poste',
    rescued_on: '2026-09-14',
    status: 'available',
    current_location: 'Lar temporário – Centro',
    description:
      'Billi é puro carinho: adora colo, se dá bem com outros cães e já sabe passear de guia. Procura uma família pra chamar de sua!',
    foster_id: 'f-ana',
    look: [
      { fur: '#F28C28', ears: '#3F2A1F', bg: BG[0], patch: '#F8D2A8' },
      { fur: '#F28C28', ears: '#3F2A1F', bg: BG[2], patch: '#F8D2A8' },
    ],
  },
  {
    name: 'Dalila',
    sex: 'female',
    age_estimate: '1 ano',
    size: 'medium',
    traits: { docile: true, neutered: false, dewormed: true, deparasitized: true },
    found_at: 'Beira da rodovia, perto do posto',
    rescued_on: '2026-10-03',
    status: 'in_foster',
    current_location: 'Lar temporário – Vila Nova',
    description: 'Brincalhona e muito esperta. Aguardando castração para entrar na lista de adoção.',
    foster_id: 'f-carla',
    look: [{ fur: '#2d211a', ears: '#1a120d', bg: BG[3], muzzle: '#c9a27e' }],
  },
  {
    name: 'Lili',
    sex: 'female',
    age_estimate: '4 meses',
    size: 'small',
    traits: { docile: true, neutered: false, dewormed: true, deparasitized: false },
    found_at: 'Caixa de papelão em frente ao mercado',
    rescued_on: '2026-11-08',
    status: 'in_treatment',
    current_location: 'Clínica parceira',
    description: 'Chegou com sarna e muito magrinha. Está respondendo bem ao tratamento.',
    foster_id: null,
    look: [{ fur: '#f4e2c8', ears: '#d9b48a', bg: BG[4] }],
  },
  {
    name: 'Nina',
    sex: 'female',
    age_estimate: '5 anos',
    size: 'medium',
    traits: { docile: true, neutered: true, dewormed: true, deparasitized: true },
    found_at: 'Terreno baldio no Bairro Alto',
    rescued_on: '2026-07-21',
    status: 'adopted',
    current_location: 'Adotada 💚',
    description: 'Nina encontrou sua família em novembro! Mandam fotos dela dormindo no sofá.',
    foster_id: null,
    look: [{ fur: '#b5651d', ears: '#5a3214', bg: BG[1] }],
  },
  {
    name: 'Flora',
    sex: 'female',
    age_estimate: '8 meses',
    size: 'small',
    traits: { docile: true, neutered: true, dewormed: true, deparasitized: true },
    found_at: 'Ninhada abandonada na estrada rural',
    rescued_on: '2026-08-30',
    status: 'deceased',
    current_location: '—',
    description:
      'Flora era curiosa e cheia de energia. Infelizmente nos deixou. Obrigada a todos que cuidaram dela. 🕊️',
    foster_id: null,
    look: [{ fur: '#fff7ee', ears: '#F28C28', bg: BG[2], patch: '#F28C28' }],
  },
  {
    name: 'Matilda',
    sex: 'female',
    age_estimate: '7 anos',
    size: 'large',
    traits: { docile: true, neutered: true, dewormed: true, deparasitized: true },
    found_at: 'Atropelada na avenida principal',
    rescued_on: '2026-11-19',
    status: 'in_treatment',
    current_location: 'Clínica parceira',
    description: 'Fraturou a pata traseira. Passou por cirurgia e está em recuperação.',
    foster_id: null,
    look: [{ fur: '#c8a165', ears: '#6b4a24', bg: BG[0] }],
  },
  {
    name: 'Hermes',
    sex: 'male',
    age_estimate: '3 anos',
    size: 'large',
    traits: { docile: true, neutered: true, dewormed: true, deparasitized: true },
    found_at: 'Porta da escola municipal',
    rescued_on: '2026-06-02',
    status: 'available',
    current_location: 'Lar temporário – Centro',
    description: 'Grandão gentil. Ótimo com crianças, um pouco tímido com gatos.',
    foster_id: 'f-ana',
    look: [{ fur: '#3F2A1F', ears: '#1f140e', bg: BG[1], muzzle: '#F8D2A8' }],
  },
  {
    name: 'Pippo',
    sex: 'male',
    age_estimate: '2 meses',
    size: 'small',
    traits: { docile: true, neutered: false, dewormed: false, deparasitized: false },
    found_at: 'Embaixo de um carro no estacionamento',
    rescued_on: '2026-11-27',
    status: 'rescued',
    current_location: 'Avaliação inicial',
    description: 'Resgatado esta semana. Vai fazer os primeiros exames.',
    foster_id: null,
    look: [{ fur: '#e3c39a', ears: '#F28C28', bg: BG[4] }],
  },
  {
    name: 'Valquíria',
    sex: 'female',
    age_estimate: '4 anos',
    size: 'medium',
    traits: { docile: true, neutered: true, dewormed: true, deparasitized: true },
    found_at: 'Feira de domingo',
    rescued_on: '2026-05-10',
    status: 'adopted',
    current_location: 'Adotada 💚',
    description: 'Valquíria foi adotada em outubro e virou a guardiã do quintal.',
    foster_id: null,
    look: [{ fur: '#8a8a8a', ears: '#4a4a4a', bg: BG[3], patch: '#ffffff' }],
  },
  {
    name: 'Bekir',
    sex: 'male',
    age_estimate: '6 anos',
    size: 'medium',
    traits: { docile: false, neutered: true, dewormed: true, deparasitized: true },
    found_at: 'Sítio abandonado',
    rescued_on: '2026-09-28',
    status: 'missing',
    current_location: 'perto da praça da Vila Nova, 29/11 à noite',
    description: 'Desconfiado no início, mas muito leal. Precisa de adotante com paciência.',
    foster_id: 'f-carla',
    look: [{ fur: '#d4a373', ears: '#3F2A1F', bg: BG[2] }],
  },
  {
    name: 'Dionísio',
    sex: 'male',
    age_estimate: '1-2 anos',
    size: 'large',
    traits: { docile: true, neutered: true, dewormed: true, deparasitized: true },
    found_at: 'Posto de gasolina na saída da cidade',
    rescued_on: '2026-10-15',
    status: 'available',
    current_location: 'Lar temporário – Jardim',
    description: 'Festeiro! Abana o rabo pra todo mundo. Precisa de espaço para correr.',
    foster_id: 'f-bia',
    look: [{ fur: '#f0d9b5', ears: '#b07a3e', bg: BG[0], patch: '#b07a3e' }],
  },
  {
    name: 'Puma',
    sex: 'female',
    age_estimate: '10 anos',
    size: 'medium',
    traits: { docile: true, neutered: true, dewormed: true, deparasitized: true },
    found_at: 'Rua do Comércio',
    rescued_on: '2026-08-05',
    status: 'deceased',
    current_location: '—',
    description: 'Puma nos deixou em outubro, cercada de carinho. Obrigada a todos que ajudaram.',
    foster_id: null,
    look: [{ fur: '#1f1f1f', ears: '#0d0d0d', bg: BG[1], muzzle: '#d8d0c4' }],
  },
]

const slugify = (s: string) =>
  s
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')

export function buildDogs(): Dog[] {
  return seeds.map(({ look, ...d }) => {
    const slug = slugify(d.name)
    const id = `dog-${slug}`
    return { ...d, id, slug, photos: photos(id, look) }
  })
}

let n = 0
const tl = (
  dog: string,
  date: string,
  type: TimelineEntry['type'],
  text: string,
  new_status: DogStatus | null = null,
): TimelineEntry => ({
  id: `tl-${++n}`,
  dog_id: `dog-${dog}`,
  date,
  type,
  text,
  new_status,
  photo_url: null,
  created_at: `${date}T12:00:00Z`,
})

export function buildTimeline(): TimelineEntry[] {
  return [
    tl(
      'billi',
      '2026-09-14',
      'rescue',
      'Resgatado na Praça da Matriz, assustado mas sem ferimentos.',
      'rescued',
    ),
    tl(
      'billi',
      '2026-09-16',
      'vet',
      'Check-up completo. Exames ok! Recebeu vermífugo e antipulgas.',
      'in_treatment',
    ),
    tl('billi', '2026-09-20', 'foster_change', 'Foi para o LT da Ana, no Centro.', 'in_foster'),
    tl('billi', '2026-10-12', 'vet', 'Castração feita, recuperação tranquila.'),
    tl('billi', '2026-10-26', 'update', 'Liberado para adoção! 🧡', 'available'),

    tl('dalila', '2026-10-03', 'rescue', 'Resgatada na beira da rodovia.', 'rescued'),
    tl('dalila', '2026-10-05', 'medication', 'Iniciou antibiótico por 7 dias (ferida na pata).'),
    tl('dalila', '2026-10-14', 'foster_change', 'Mudou para o LT da Carla, Vila Nova.', 'in_foster'),

    tl('lili', '2026-11-08', 'rescue', 'Encontrada numa caixa em frente ao mercado.', 'rescued'),
    tl('lili', '2026-11-09', 'vet', 'Diagnóstico: sarna demodécica e desnutrição.', 'in_treatment'),
    tl('lili', '2026-11-22', 'medication', 'Segunda dose do tratamento. Pelinho começando a crescer!'),

    tl('nina', '2026-07-21', 'rescue', 'Resgatada no Bairro Alto.', 'rescued'),
    tl('nina', '2026-08-02', 'vet', 'Castração + vacinas.'),
    tl('nina', '2026-08-10', 'update', 'Disponível para adoção.', 'available'),
    tl('nina', '2026-11-15', 'adoption', 'Adotada pela família Souza! 💚', 'adopted'),

    tl('flora', '2026-08-30', 'rescue', 'Resgatada com mais 3 irmãos na estrada rural.', 'rescued'),
    tl('flora', '2026-09-25', 'vet', 'Vacinas e castração.'),
    tl('flora', '2026-10-01', 'update', 'Pronta para adoção!', 'available'),
    tl('flora', '2026-11-30', 'death', 'Flora descansou. Obrigada por tanto amor. 🕊️', 'deceased'),

    tl(
      'matilda',
      '2026-11-19',
      'rescue',
      'Atropelada; socorrida por uma moradora que nos chamou.',
      'rescued',
    ),
    tl('matilda', '2026-11-20', 'vet', 'Cirurgia ortopédica na pata traseira.', 'in_treatment'),
    tl('matilda', '2026-11-28', 'medication', 'Anti-inflamatório e analgésico por mais 10 dias.'),

    tl('hermes', '2026-06-02', 'rescue', 'Apareceu na porta da escola.', 'rescued'),
    tl('hermes', '2026-07-01', 'update', 'Disponível para adoção.', 'available'),

    tl('pippo', '2026-11-27', 'rescue', 'Resgatado embaixo de um carro no estacionamento.', 'rescued'),

    tl('valquiria', '2026-05-10', 'rescue', 'Resgatada na feira.', 'rescued'),
    tl('valquiria', '2026-06-01', 'update', 'Disponível para adoção.', 'available'),
    tl('valquiria', '2026-10-18', 'adoption', 'Adotada! 💚', 'adopted'),

    tl('bekir', '2026-09-28', 'rescue', 'Resgatado em sítio abandonado.', 'rescued'),
    tl('bekir', '2026-10-10', 'foster_change', 'Foi para o LT da Carla.', 'in_foster'),
    tl(
      'bekir',
      '2026-11-29',
      'missing',
      'Fugiu do LT pelo portão. Visto perto da praça da Vila Nova. Se vir, avise!',
      'missing',
    ),

    tl('dionisio', '2026-10-15', 'rescue', 'Resgatado no posto de gasolina.', 'rescued'),
    tl('dionisio', '2026-11-05', 'vet', 'Castrado e vacinado.'),
    tl('dionisio', '2026-11-12', 'update', 'Disponível para adoção!', 'available'),

    tl('puma', '2026-08-05', 'rescue', 'Resgatada idosa e com tumor de mama.', 'rescued'),
    tl('puma', '2026-08-20', 'vet', 'Cirurgia para retirada do tumor.', 'in_treatment'),
    tl('puma', '2026-10-09', 'death', 'Puma descansou. Obrigada por tanto amor. 🕊️', 'deceased'),
  ]
}

export function buildFundraisers(): Fundraiser[] {
  return [
    {
      id: 'fr-matilda',
      dog_id: 'dog-matilda',
      type: 'vaquinha',
      title: 'Cirurgia da Matilda',
      description: 'Ajude a pagar a cirurgia ortopédica e a recuperação da Matilda.',
      goal_cents: 280000,
      raised_cents: 164550,
      status: 'open',
      created_on: '2026-11-20',
    },
    {
      id: 'fr-lili',
      dog_id: 'dog-lili',
      type: 'medication',
      title: 'Tratamento de sarna da Lili',
      description: 'Medicação e banhos terapêuticos por 2 meses.',
      goal_cents: 60000,
      raised_cents: 21000,
      status: 'open',
      created_on: '2026-11-10',
    },
    {
      id: 'fr-racao-dez',
      dog_id: null,
      type: 'food',
      title: 'Ração de dezembro',
      description: 'Precisamos de 120 kg de ração para os LTs neste mês.',
      goal_cents: 90000,
      raised_cents: 18000,
      status: 'open',
      created_on: '2026-12-01',
    },
    {
      id: 'fr-transporte-pippo',
      dog_id: 'dog-pippo',
      type: 'transport',
      title: 'Carona para o Pippo até a clínica',
      description: 'Alguém com carro pode levar o Pippo na terça às 9h?',
      goal_cents: 0,
      raised_cents: 0,
      status: 'open',
      created_on: '2026-11-28',
    },
    {
      id: 'fr-lt',
      dog_id: null,
      type: 'foster',
      title: 'Procuramos lar temporário',
      description: 'Precisamos de 2 LTs para filhotes. O grupo cobre ração e veterinário.',
      goal_cents: 0,
      raised_cents: 0,
      status: 'open',
      created_on: '2026-11-25',
    },
    {
      id: 'fr-puma',
      dog_id: 'dog-puma',
      type: 'vaquinha',
      title: 'Cirurgia da Puma',
      description: 'Retirada de tumor de mama.',
      goal_cents: 150000,
      raised_cents: 150000,
      status: 'closed',
      created_on: '2026-08-10',
    },
  ]
}

let f = 0
const fe = (
  date: string,
  kind: FinanceEntry['kind'],
  category: FinanceEntry['category'],
  amount_cents: number,
  description: string,
  dog?: string,
  fundraiser_id?: string,
): FinanceEntry => ({
  id: `fe-${++f}`,
  date,
  kind,
  category,
  amount_cents,
  description,
  dog_id: dog ? `dog-${dog}` : null,
  fundraiser_id: fundraiser_id ?? null,
})

export function buildFinances(): FinanceEntry[] {
  return [
    // Outubro
    fe('2026-10-02', 'income', 'donation', 50000, 'Doações via Pix'),
    fe('2026-10-05', 'expense', 'medication', 8500, 'Antibiótico', 'dalila'),
    fe('2026-10-08', 'expense', 'food', 32000, 'Ração 40 kg'),
    fe('2026-10-09', 'expense', 'vet', 12000, 'Atendimento final', 'puma'),
    fe('2026-10-12', 'expense', 'vet', 18000, 'Castração', 'billi'),
    fe('2026-10-14', 'expense', 'transport', 4000, 'Uber até o LT', 'dalila'),
    fe('2026-10-20', 'income', 'donation', 35000, 'Bazar beneficente'),
    fe('2026-10-25', 'expense', 'foster', 15000, 'Ajuda de custo LT Carla'),
    // Novembro
    fe('2026-11-01', 'income', 'donation', 62000, 'Doações via Pix'),
    fe('2026-11-05', 'expense', 'vet', 36000, 'Castração + vacinas', 'dionisio'),
    fe('2026-11-09', 'expense', 'vet', 14000, 'Consulta e raspado de pele', 'lili'),
    fe('2026-11-10', 'expense', 'medication', 9800, 'Medicação sarna', 'lili', 'fr-lili'),
    fe('2026-11-11', 'income', 'donation', 21000, 'Vaquinha da Lili', 'lili', 'fr-lili'),
    fe('2026-11-12', 'expense', 'food', 29500, 'Ração 35 kg'),
    fe('2026-11-15', 'expense', 'transport', 6000, 'Transporte adoção', 'nina'),
    fe('2026-11-20', 'expense', 'vet', 180000, 'Cirurgia ortopédica', 'matilda', 'fr-matilda'),
    fe('2026-11-21', 'income', 'donation', 164550, 'Vaquinha da Matilda', 'matilda', 'fr-matilda'),
    fe('2026-11-25', 'expense', 'foster', 15000, 'Ajuda de custo LT Carla'),
    fe('2026-11-28', 'expense', 'medication', 7200, 'Anti-inflamatório', 'matilda'),
    fe('2026-11-29', 'expense', 'other', 3500, 'Coleira e guia'),
    // Dezembro
    fe('2026-12-01', 'income', 'donation', 18000, 'Ração de dezembro', undefined, 'fr-racao-dez'),
  ]
}

export function buildFosters(): Foster[] {
  return [
    { id: 'f-ana', name: 'Ana', phone: '(00) 90000-0001', neighborhood: 'Centro' },
    { id: 'f-carla', name: 'Carla', phone: '(00) 90000-0002', neighborhood: 'Vila Nova' },
    { id: 'f-bia', name: 'Bia', phone: '(00) 90000-0003', neighborhood: 'Jardim' },
  ]
}

export function buildSettings(): Settings {
  return {
    pix_key: 'pix@peludinhos.exemplo',
    pix_holder: 'Peludinhos Causa Animal',
    pix_city: 'Sua cidade',
    adoption_contact_name: 'Ana',
    adoption_contact_phone: '(00) 90000-0000',
    instagram: '@peludinhos.causaanimal',
    group_link: 'https://chat.whatsapp.com/SEU-CONVITE-AQUI',
  }
}
