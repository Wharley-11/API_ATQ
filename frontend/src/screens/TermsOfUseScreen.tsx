import LegalDocument from "@/features/legal/components/LegalDocument"

export default function TermsOfUseScreen({ onBack }: { onBack: () => void }) {
  return (
    <LegalDocument
      title="Termos de Uso"
      description="Estes Termos regulam o acesso e a utilização do Alcateia App, uma plataforma social voltada à comunidade universitária. Ao criar uma conta ou utilizar o serviço, você declara que leu e concorda com estas condições."
      onBack={onBack}
      sections={[
        {
          title: "Elegibilidade e aceitação",
          content: (
            <p>
              Você deve ter capacidade legal para aceitar estes Termos. Caso
              seja menor de idade, o uso deverá ocorrer com autorização e
              supervisão do responsável legal, conforme a legislação aplicável.
            </p>
          ),
        },
        {
          title: "Conta e segurança",
          content: (
            <p>
              Você é responsável por fornecer informações corretas, manter suas
              credenciais protegidas e comunicar imediatamente qualquer uso não
              autorizado. A conta é pessoal e não deve ser vendida, cedida ou
              compartilhada.
            </p>
          ),
        },
        {
          title: "Conteúdo do usuário",
          content: (
            <>
              <p>
                Você mantém a titularidade do conteúdo que publicar. Ao
                disponibilizá-lo, concede ao Alcateia App licença não exclusiva,
                gratuita e limitada para armazenar, reproduzir e exibir esse
                conteúdo somente na medida necessária à operação do serviço.
              </p>
              <p>
                Você declara possuir os direitos e autorizações necessários
                sobre o material publicado, inclusive imagem, voz e propriedade
                intelectual de terceiros.
              </p>
            </>
          ),
        },
        {
          title: "Condutas proibidas",
          content: (
            <p>
              É proibido publicar conteúdo ilegal, discriminatório, ameaçador,
              fraudulento, difamatório ou que viole direitos de terceiros;
              praticar assédio; disseminar malware ou spam; manipular métricas;
              acessar contas alheias; ou comprometer a segurança da plataforma.
            </p>
          ),
        },
        {
          title: "Moderação e denúncias",
          content: (
            <p>
              O Alcateia App poderá analisar denúncias, limitar alcance, remover
              conteúdo e suspender contas quando houver indícios de violação
              destes Termos ou da lei, considerando contexto, gravidade,
              reincidência e direitos de defesa.
            </p>
          ),
        },
        {
          title: "Compras e serviços de terceiros",
          content: (
            <p>
              Ofertas, pagamentos, eventos, links e serviços de terceiros podem
              estar sujeitos a regras próprias. Antes de concluir uma transação,
              verifique preço, prazo, política de cancelamento e a identidade do
              fornecedor responsável.
            </p>
          ),
        },
        {
          title: "Disponibilidade e alterações",
          content: (
            <p>
              O serviço pode sofrer manutenções, atualizações ou interrupções.
              Funcionalidades poderão ser modificadas ou descontinuadas por
              razões de segurança, conformidade legal ou evolução do produto.
            </p>
          ),
        },
        {
          title: "Suspensão e encerramento",
          content: (
            <p>
              Você pode deixar de usar o serviço a qualquer momento. O Alcateia
              App poderá suspender ou encerrar o acesso em caso de violação,
              fraude, risco à comunidade, ordem legal ou necessidade de proteção
              da plataforma.
            </p>
          ),
        },
        {
          title: "Responsabilidade",
          content: (
            <p>
              Na extensão permitida por lei, o Alcateia App não responde por
              conteúdo de usuários, decisões tomadas com base em publicações,
              indisponibilidades fora de seu controle ou serviços de terceiros,
              sem afastar direitos obrigatórios do consumidor.
            </p>
          ),
        },
        {
          title: "Lei aplicável e contato",
          content: (
            <p>
              Estes Termos são regidos pelas leis brasileiras. Dúvidas,
              solicitações ou denúncias podem ser enviadas pelo canal de suporte
              disponibilizado no aplicativo, preservado o acesso aos órgãos de
              defesa do consumidor e ao foro competente previsto em lei.
            </p>
          ),
        },
      ]}
    />
  )
}
