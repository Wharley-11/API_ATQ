import LegalDocument from "@/features/legal/components/LegalDocument"

export default function PrivacyPolicyScreen({
  onBack,
}: {
  onBack: () => void
}) {
  return (
    <LegalDocument
      title="Política de Privacidade"
      description="Esta Política explica como o Alcateia App trata dados pessoais durante o cadastro e o uso de suas funcionalidades sociais, de eventos e de loja, em conformidade com a legislação aplicável, incluindo a LGPD."
      onBack={onBack}
      sections={[
        {
          title: "Dados que podemos coletar",
          content: (
            <p>
              Podemos tratar dados de cadastro, como nome, e-mail, foto e
              vínculo universitário; conteúdo e interações, como publicações,
              curtidas, favoritos e denúncias; dados de compras; preferências;
              registros técnicos do dispositivo e informações fornecidas ao
              suporte.
            </p>
          ),
        },
        {
          title: "Como usamos os dados",
          content: (
            <p>
              Utilizamos os dados para criar e proteger contas, entregar o feed
              e as demais funcionalidades, personalizar a experiência, processar
              solicitações e compras, prevenir fraude e abuso, moderar conteúdo,
              prestar suporte e cumprir obrigações legais.
            </p>
          ),
        },
        {
          title: "Bases legais",
          content: (
            <p>
              O tratamento poderá se apoiar na execução de contrato, cumprimento
              de obrigação legal ou regulatória, exercício regular de direitos,
              legítimo interesse, prevenção à fraude e consentimento, conforme a
              finalidade e os requisitos previstos na LGPD.
            </p>
          ),
        },
        {
          title: "Conteúdo público e visibilidade",
          content: (
            <p>
              Informações publicadas em áreas sociais podem ficar visíveis para
              outros usuários. Antes de publicar, evite compartilhar dados
              sensíveis ou informações que não deseja tornar acessíveis à
              comunidade.
            </p>
          ),
        },
        {
          title: "Compartilhamento",
          content: (
            <p>
              Dados poderão ser compartilhados com fornecedores de hospedagem,
              autenticação, pagamentos, análise, comunicação e segurança,
              limitados ao necessário; com parceiros responsáveis por uma
              transação solicitada; ou com autoridades, quando exigido por lei.
            </p>
          ),
        },
        {
          title: "Transferências internacionais",
          content: (
            <p>
              Alguns fornecedores podem processar dados em outros países. Nesses
              casos, serão adotadas medidas compatíveis com a legislação para
              assegurar proteção e obrigações contratuais de privacidade.
            </p>
          ),
        },
        {
          title: "Retenção e exclusão",
          content: (
            <p>
              Conservamos dados pelo período necessário às finalidades
              descritas, à segurança da comunidade e ao cumprimento de
              obrigações legais. Depois disso, os dados serão eliminados ou
              anonimizados, salvo quando a manutenção for autorizada ou exigida
              por lei.
            </p>
          ),
        },
        {
          title: "Segurança",
          content: (
            <p>
              Aplicamos medidas técnicas e organizacionais razoáveis para
              reduzir riscos de acesso, alteração, perda e divulgação indevidos.
              Usuários também devem manter senhas fortes, dispositivos
              atualizados e atenção a tentativas de fraude.
            </p>
          ),
        },
        {
          title: "Seus direitos",
          content: (
            <p>
              Nos termos da LGPD, você pode solicitar confirmação e acesso,
              correção, anonimização, bloqueio ou eliminação, portabilidade,
              informação sobre compartilhamentos, revisão de decisões
              automatizadas e revogação do consentimento, quando aplicável.
            </p>
          ),
        },
        {
          title: "Crianças e adolescentes",
          content: (
            <p>
              Dados de crianças e adolescentes devem ser tratados em seu melhor
              interesse e conforme as exigências legais. Responsáveis podem
              contatar o suporte para solicitações relacionadas a contas de
              menores.
            </p>
          ),
        },
        {
          title: "Cookies, atualizações e contato",
          content: (
            <p>
              Podemos usar cookies e tecnologias equivalentes necessários, de
              segurança e de preferência. Esta Política poderá ser atualizada
              para refletir mudanças legais ou operacionais. Solicitações de
              privacidade podem ser enviadas pelo suporte do aplicativo.
            </p>
          ),
        },
      ]}
    />
  )
}
