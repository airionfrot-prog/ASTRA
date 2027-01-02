import { createInterface as slidesReadLines } from 'node:readline'
import { closeSync as slidesCloseLog, existsSync as slidesExists, openSync as slidesOpenLog } from 'node:fs'
import { createServer as slidesPipeServer } from 'node:net'

function createSlidesService(directory) {
 let child, connection, starting, sequence = 0
 const waiting = new Map()
 async function start() {
  if (globalThis.process.platform!=='win32') throw Error('GenOffice Slides: нативный редактор в этой сборке доступен только на Windows')
  const executable = join(directory, 'node_modules', 'electron', 'dist', 'electron.exe')
  const entry = join(directory, 'apps', 'slides', 'astrid-host')
  if (!slidesExists(executable) || !slidesExists(entry)) throw Error('Сборка GenOffice Slides не установлена')
  const path = '\\\\.\\pipe\\astrid-slides-'+randomUUID()
  const pipe = slidesPipeServer()
  await new Promise((ready,fail)=>pipe.once('error',fail).listen(path,ready))
  const environment={...globalThis.process.env}
  delete environment.ELECTRON_RUN_AS_NODE
  let log, process
  try{
   log=slidesOpenLog(join(directory,'..','slides-service.log'),'a')
   process=child=spawn(executable,[entry,'--astrid-pipe='+path],{windowsHide:true,env:environment,stdio:['ignore',log,log]})
  }catch(error){pipe.close();throw error}
  finally{if(log!==undefined)slidesCloseLog(log)}
  return new Promise((ready,fail)=>{
  const timeout=setTimeout(()=>{disconnected();fail(Error('Сервис GenOffice не запустился'))},18000)
  pipe.once('connection', socket=>{
   if(child!==process){socket.destroy();return}
   clearTimeout(timeout)
   pipe.close()
   connection=socket
   socket.on('error',disconnected).on('close',disconnected)
   ready(socket)
   slidesReadLines({ input: socket }).on('line', line => {
   try {
    const data = JSON.parse(line)
    waiting.get(data.id)?.(data)
   } catch {}
   })
  })
  function disconnected() {
   if (child !== process) return
   clearTimeout(timeout)
   if(pipe.listening)pipe.close()
   connection?.destroy()
   connection=undefined
   child = undefined
   if(process.exitCode===null)process.kill()
   fail(Error('Сервис GenOffice Slides остановился'))
   for (const complete of waiting.values()) complete({ error: 'Сервис GenOffice Slides остановился' })
  }
  process.on('exit', disconnected).on('error', disconnected)
  })
 }
 return {
  async request(command) {
   if (command.action === 'close') {
    if (connection && /^[a-f0-9]{48}$/.test(command.token)) connection.write(JSON.stringify(command) + '\n')
    return { ok: true }
   }
   if (command.action !== 'open' || typeof command.bytes !== 'string' || !command.bytes.startsWith('UEsDB')) {
    throw Error('Ожидается презентация PPTX')
   }
   const socket = connection ?? await (starting ??= start().finally(()=>{starting=undefined}))
   const id = String(++sequence)
   return new Promise((complete, fail) => {
    const timer = setTimeout(() => {
     waiting.delete(id)
     fail(Error('Сервис GenOffice Slides не ответил'))
    }, 25000)
    waiting.set(id, result => {
     clearTimeout(timer)
     waiting.delete(id)
     if (result.error) fail(Error(result.error))
     else complete(result)
    })
    socket.write(JSON.stringify({ id, action: 'open', bytes: command.bytes }) + '\n')
   })
  },
  dispose() {
   if (connection) connection.end()
   else if(child) child.kill()
  },
 }
}
