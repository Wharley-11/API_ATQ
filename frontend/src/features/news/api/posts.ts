import ana from "@/imports/IMG_5229__1_.png"
import davi from "@/imports/20260703_215322__1_-1.jpg"
import wharley from "@/imports/20250304_153619__1___1_.jpg"
import type { Post } from "@/features/news/types"

export const NEWS_POSTS: Post[] = [
  {
    id: 1,
    title:
      "PDA + ATQ -> ENERGIAAA! Venha beber conosco no evento mais famoso da UFSC",
    description:
      "O maior evento de BEBEDEIRA da cidade contará com a presença de inumeras atléticas, porém a melhor estará lá: ATQ!",
    cover: "https://i.ibb.co/FLNvhNfY/100-4999.jpg",
    avatar: ana,
    author: "Diretora de Eventos",
    date: "20 ago",
    tag: "Festa",
    eventDay: 20,
  },
  {
    id: 2,
    title:
      "Júlio vai se embreagar de novo, vai perder esse ATQUERO? Venha no PIRANHAS BAR",
    description:
      "Conferência semestral de bêbados traz alegria com Júlio embreagado dizendo as melhores bobagens da Terra.",
    cover: "https://i.ibb.co/MxcQV1Xc/8fb45ca9-7cff-45ab-bdfc-49d60ce8c02f.jpg",
    avatar: ana,
    author: "Ana Dura",
    date: "18 ago",
    tag: "Eventos",
    eventDay: 18,
  },
  {
    id: 3,
    title: "Jogos e esportes, tem como ficar melhor? SIM, JOGOS ALCOÓLICOS!",
    description:
      "A organização anunciou os JOGOS ALCOÓLICOS. Por que você não vêm participar dessa loucura em conjunta com a ATQ?",
    cover: "https://i.ibb.co/ZRVrCz8r/SAM-0255.jpg",
    avatar: davi,
    author: "Davi - Vice Presidente",
    date: "15 ago",
    tag: "Esportes",
    eventDay: 15,
  },
  {
    id: 4,
    title:
      "Alcateia App, já já no ano que vêm. VENHA RECARREGAR O CARTÃO DO RU!",
    description:
      "O PROGRAMADOR FICOU LOUCO, você calouro agora pode recarregar o cartão do RU mais fácil!",
    cover:
      "https://images.unsplash.com/photo-1505373877841-8d25f7d46678?w=700&h=380&fit=crop&auto=format",
    avatar: wharley,
    author: "Wharley",
    date: "12 ago",
    tag: "Tecnologia",
    eventDay: 12,
  },
]
