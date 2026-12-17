import { bloquesRespuesta, fragmentosNegrita } from '../utils/respuestaChat.js'

function ContenidoInline({ texto }) {
  return <>{fragmentosNegrita(texto).map((fragmento, indice) =>
    fragmento.tipo === 'negrita'
      ? <strong key={indice}>{fragmento.texto}</strong>
      : <span key={indice}>{fragmento.texto}</span>
  )}</>
}

export default function RespuestaChatFormateada({ texto }) {
  return <div className="med-chat-answer">
    {bloquesRespuesta(texto).map((bloque, indice) => {
      if (bloque.tipo === 'titulo') {
        const Tag = bloque.nivel === 1 ? 'h3' : 'h4'
        return <Tag key={indice}><ContenidoInline texto={bloque.texto} /></Tag>
      }
      if (bloque.tipo === 'subtitulo') {
        return <h4 key={indice}><ContenidoInline texto={bloque.texto} /></h4>
      }
      if (bloque.tipo === 'lista') {
        return <ul key={indice}>{bloque.items.map((item, itemIndice) =>
          <li key={itemIndice}><ContenidoInline texto={item} /></li>
        )}</ul>
      }
      if (bloque.tipo === 'ordenada') {
        return <ol key={indice}>{bloque.items.map((item, itemIndice) =>
          <li key={itemIndice}><ContenidoInline texto={item} /></li>
        )}</ol>
      }
      return <p key={indice}><ContenidoInline texto={bloque.texto} /></p>
    })}
  </div>
}
